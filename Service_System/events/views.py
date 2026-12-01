import hmac
from datetime import date
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.http import FileResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST
from rest_framework import permissions, serializers, status, viewsets
from rest_framework.authtoken.models import Token
from rest_framework.authtoken.views import ObtainAuthToken
from rest_framework.decorators import action, api_view
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from .models import Event, Post
from .negotiation import PrivateImageNegotiation
from .serializers import EventSerializer, PostSerializer, ReviewSerializer, LecturePostSerializer


def filtered_events(queryset, params):
    for key, choices in [('class_name', {'cat', 'dog'}), ('review_status', {'unread', 'reviewed'})]:
        value = params.get(key, '')
        if value:
            if value not in choices:
                raise serializers.ValidationError({key: '지원하지 않는 필터입니다.'})
            queryset = queryset.filter(**{key: value})
    if params.get('zone_id'):
        queryset = queryset.filter(zone_id=params['zone_id'])
    if params.get('date'):
        try:
            day = date.fromisoformat(params['date'])
        except ValueError:
            raise serializers.ValidationError({'date': 'YYYY-MM-DD 형식으로 입력하세요.'})
        queryset = queryset.filter(captured_at__date=day)
    return queryset


def image_response(obj):
    response = FileResponse(obj.image.open('rb'), content_type='image/png' if obj.image.name.lower().endswith('.png') else 'image/jpeg')
    response['Cache-Control'] = 'private, no-store'
    response['X-Content-Type-Options'] = 'nosniff'
    return response


class LoginToken(ObtainAuthToken):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'login'


@api_view(['GET'])
def me(request):
    return Response({'username': request.user.username, 'server_time': timezone.now().isoformat()})


class EventViewSet(viewsets.ModelViewSet):
    serializer_class = EventSerializer
    http_method_names = ['get', 'post', 'patch', 'delete', 'head', 'options']

    def get_queryset(self):
        qs = Event.objects.filter(owner=self.request.user)
        return filtered_events(qs, self.request.query_params) if self.action == 'list' else qs

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        existing = Event.objects.filter(owner=request.user, client_event_id=data['client_event_id']).first()
        if existing:
            return self.replay(existing, data)
        instance = Event(owner=request.user, **data)
        try:
            with transaction.atomic():
                instance.save()
        except IntegrityError:
            if instance.image and instance.image._committed:
                instance.image.storage.delete(instance.image.name)
            # Another request can win the owner+UUID unique constraint.
            existing = Event.objects.get(owner=request.user, client_event_id=data['client_event_id'])
            return self.replay(existing, data)
        return Response(self.get_serializer(instance).data, status=status.HTTP_201_CREATED)

    def replay(self, existing, data):
        for key in ['title', 'captured_at', 'class_name', 'confidence', 'zone_id']:
            if getattr(existing, key) != data[key]:
                return Response({'detail': '같은 client_event_id의 내용이 다릅니다.'}, status=409)
        # Verify that an accidental UUID reuse cannot silently discard another image.
        with existing.image.open('rb') as original:
            import hashlib
            same = hmac.compare_digest(hashlib.sha256(original.read()).digest(), hashlib.sha256(data['image'].read()).digest())
        data['image'].seek(0)
        if not same:
            return Response({'detail': '같은 client_event_id의 사진이 다릅니다.'}, status=409)
        return Response(self.get_serializer(existing).data, status=200)

    def partial_update(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = ReviewSerializer(instance, data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(EventSerializer(instance, context=self.get_serializer_context()).data)

    @action(detail=True, methods=['get'], content_negotiation_class=PrivateImageNegotiation)
    def image(self, request, pk=None):
        return image_response(self.get_object())


class PostViewSet(viewsets.ModelViewSet):
    serializer_class = PostSerializer

    def get_queryset(self):
        return Post.objects.filter(owner=self.request.user)

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)

    def perform_update(self, serializer):
        previous = serializer.instance.image
        storage, name = previous.storage, previous.name
        instance = serializer.save()
        if name and name != instance.image.name:
            transaction.on_commit(lambda: storage.delete(name))

    @action(detail=True, methods=['get'], content_negotiation_class=PrivateImageNegotiation)
    def image(self, request, pk=None):
        return image_response(self.get_object())


class LecturePostViewSet(PostViewSet):
    pagination_class = None
    serializer_class = LecturePostSerializer


def web_login(request):
    error = ''
    if request.method == 'POST':
        key = request.POST.get('token', '').strip()
        token = Token.objects.select_related('user').filter(key=key).first()
        if token and token.user.is_active:
            login(request, token.user, backend='django.contrib.auth.backends.ModelBackend')
            return redirect('gallery')
        error = '보안키를 확인해 주세요.'
    return render(request, 'events/login.html', {'error': error, 'now': timezone.localtime()})


@require_POST
def web_logout(request):
    logout(request)
    return redirect('login')


@login_required
def gallery(request):
    error = ''
    qs = Event.objects.filter(owner=request.user)
    try:
        qs = filtered_events(qs, request.GET)
    except serializers.ValidationError as exc:
        error = str(exc.detail)
        qs = qs.none()
    page = Paginator(qs, 20).get_page(request.GET.get('page'))
    query = request.GET.copy()
    query.pop('page', None)
    return render(request, 'events/gallery.html', {'page': page, 'error': error, 'query': query.urlencode(),
                                                   'now': timezone.localtime(), 'unread': Event.objects.filter(owner=request.user, review_status='unread').count()})


@login_required
def event_detail(request, pk):
    return render(request, 'events/detail.html', {'event': get_object_or_404(Event, pk=pk, owner=request.user), 'now': timezone.localtime()})


@login_required
def web_image(request, pk):
    return image_response(get_object_or_404(Event, pk=pk, owner=request.user))


@login_required
@require_POST
def web_review(request, pk):
    obj = get_object_or_404(Event, pk=pk, owner=request.user)
    value = request.POST.get('review_status')
    if value in {'reviewed', 'unread'}:
        obj.review_status = value
        obj.save(update_fields=['review_status'])
    return redirect('detail', pk=pk)


@login_required
@require_POST
def web_delete(request, pk):
    get_object_or_404(Event, pk=pk, owner=request.user).delete()
    return redirect('gallery')
