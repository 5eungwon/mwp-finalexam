import math
from datetime import datetime
from PIL import Image
from django.utils import timezone
from rest_framework import serializers
from .models import Event, Post


def validate_image(file):
    if file.size > 10 * 1024 * 1024:
        raise serializers.ValidationError('사진은 10MB 이하만 등록할 수 있습니다.')
    try:
        with Image.open(file) as img:
            if img.format not in ('JPEG', 'PNG') or img.width * img.height > 24_000_000:
                raise serializers.ValidationError('JPEG/PNG, 2400만 화소 이하 사진만 지원합니다.')
            file.name = 'capture.jpg' if img.format == 'JPEG' else 'capture.png'
            img.verify()
    except (OSError, Image.DecompressionBombError) as exc:
        raise serializers.ValidationError('유효한 사진 파일이 아닙니다.') from exc
    finally:
        file.seek(0)
    return file


class AwareDateTimeField(serializers.DateTimeField):
    def to_internal_value(self, value):
        if isinstance(value, str):
            try:
                parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
            except ValueError:
                raise serializers.ValidationError('ISO 8601 시각을 입력하세요.')
            if timezone.is_naive(parsed):
                raise serializers.ValidationError('시각에 시간대(+09:00 또는 Z)가 필요합니다.')
        return super().to_internal_value(value)


class EventSerializer(serializers.ModelSerializer):
    image = serializers.ImageField(write_only=True, validators=[validate_image])
    image_url = serializers.SerializerMethodField()
    captured_at = AwareDateTimeField()
    confidence = serializers.FloatField(min_value=0, max_value=1)
    zone_id = serializers.RegexField(r'^[a-zA-Z0-9_-]{1,40}$')

    class Meta:
        model = Event
        fields = ['id', 'client_event_id', 'title', 'captured_at', 'class_name', 'confidence', 'zone_id',
                  'image', 'image_url', 'review_status', 'created_at']
        read_only_fields = ['id', 'review_status', 'created_at']

    def get_image_url(self, obj):
        return f'/api/events/{obj.pk}/image/'

    def validate_confidence(self, value):
        if not math.isfinite(value):
            raise serializers.ValidationError('신뢰도는 유한한 숫자여야 합니다.')
        return value


class ReviewSerializer(serializers.ModelSerializer):
    class Meta:
        model = Event
        fields = ['review_status']

    def to_internal_value(self, data):
        if set(data) != {'review_status'}:
            raise serializers.ValidationError({'non_field_errors': ['review_status만 수정할 수 있습니다.']})
        return super().to_internal_value(data)


class PostSerializer(serializers.ModelSerializer):
    image = serializers.ImageField(write_only=True, validators=[validate_image])
    image_url = serializers.SerializerMethodField()

    class Meta:
        model = Post
        fields = ['id', 'title', 'text', 'image', 'image_url', 'created_at']
        read_only_fields = ['id', 'created_at']

    def get_image_url(self, obj):
        return f'/api/posts/{obj.pk}/image/'


class LecturePostSerializer(PostSerializer):
    """Preserve assessment01 array/field names, with authenticated images."""
    author = serializers.IntegerField(source='owner_id', read_only=True)
    author_name = serializers.CharField(source='owner.username', read_only=True)
    created_date = serializers.DateTimeField(source='created_at', read_only=True)
    published_date = serializers.DateTimeField(source='created_at', read_only=True)
    image = serializers.ImageField(validators=[validate_image])

    class Meta(PostSerializer.Meta):
        fields = ['id','author','author_name','title','text','created_date','published_date','image','image_url']

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data['image'] = self.get_image_url(instance)
        return data
