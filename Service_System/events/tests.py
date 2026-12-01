import io
import tempfile
import uuid
from PIL import Image
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient
from django.core.files.uploadedfile import SimpleUploadedFile
from .models import Event


def photo(color='green'):
    data = io.BytesIO()
    Image.new('RGB', (30, 20), color).save(data, format='JPEG')
    return SimpleUploadedFile('test.jpg', data.getvalue(), 'image/jpeg')


@override_settings(SECURE_SSL_REDIRECT=False)
class EventAPITests(TestCase):
    def setUp(self):
        self.media = tempfile.TemporaryDirectory()
        self.settings_override = override_settings(MEDIA_ROOT=self.media.name)
        self.settings_override.enable()
        self.addCleanup(self.settings_override.disable)
        self.addCleanup(self.media.cleanup)
        self.user = get_user_model().objects.create_user('petlog5579', password='testing-password-only')
        self.other = get_user_model().objects.create_user('other', password='testing-password-only')
        self.token = Token.objects.create(user=self.user)
        self.client = APIClient()
        self.client.credentials(HTTP_AUTHORIZATION='Token ' + self.token.key)

    def payload(self, **changes):
        data = {'client_event_id': str(uuid.uuid4()), 'title': '5579 테스트', 'captured_at': '2026-12-01T14:00:00+09:00',
                'class_name': 'cat', 'confidence': .9, 'zone_id': 'rest', 'image': photo()}
        data.update(changes)
        return data

    def create(self, **changes):
        response = self.client.post('/api/events/', self.payload(**changes), format='multipart')
        self.assertEqual(response.status_code, 201, response.data)
        return response.data

    def test_create_and_private_image(self):
        event = self.create()
        self.assertEqual(event['review_status'], 'unread')
        self.assertNotIn('image', event)
        result = self.client.get(event['image_url'], HTTP_ACCEPT='image/*')
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result['Cache-Control'], 'private, no-store')
        self.assertEqual(result['Content-Type'], 'image/jpeg')
        result.close()

    def test_requires_token(self):
        self.client.credentials()
        self.assertEqual(self.client.get('/api/events/').status_code, 401)
        self.assertEqual(self.client.post('/api/events/', self.payload(), format='multipart').status_code, 401)

    def test_cross_owner_list_image_patch_delete(self):
        event = self.create()
        other_key = Token.objects.create(user=self.other).key
        self.client.credentials(HTTP_AUTHORIZATION='Token ' + other_key)
        self.assertEqual(self.client.get('/api/events/').data['count'], 0)
        for method, suffix, data in [('get', '/image/', {}), ('patch', '/', {'review_status': 'reviewed'}), ('delete', '/', {})]:
            response = getattr(self.client, method)(f'/api/events/{event["id"]}{suffix}', data, format='json')
            self.assertEqual(response.status_code, 404)

    def test_uuid_replay_one_row(self):
        event_id = str(uuid.uuid4())
        first = self.create(client_event_id=event_id)
        replay = self.client.post('/api/events/', self.payload(client_event_id=event_id), format='multipart')
        self.assertEqual(replay.status_code, 200)
        self.assertEqual(first['id'], replay.data['id'])
        self.assertEqual(Event.objects.count(), 1)

    def test_uuid_conflicting_metadata(self):
        key = str(uuid.uuid4())
        self.create(client_event_id=key)
        result = self.client.post('/api/events/', self.payload(client_event_id=key, zone_id='other'), format='multipart')
        self.assertEqual(result.status_code, 409)

    def test_uuid_conflicting_image(self):
        key = str(uuid.uuid4())
        self.create(client_event_id=key)
        result = self.client.post('/api/events/', self.payload(client_event_id=key, image=photo('blue')), format='multipart')
        self.assertEqual(result.status_code, 409)

    def test_same_uuid_allowed_for_different_owner(self):
        key = str(uuid.uuid4())
        self.create(client_event_id=key)
        self.client.credentials(HTTP_AUTHORIZATION='Token ' + Token.objects.create(user=self.other).key)
        self.create(client_event_id=key)
        self.assertEqual(Event.objects.count(), 2)

    def test_filters_and_persist_review(self):
        cat = self.create()
        self.create(class_name='dog', captured_at='2026-11-30T23:59:59+09:00')
        result = self.client.get('/api/events/?date=2026-12-01&class_name=cat&zone_id=rest&review_status=unread')
        self.assertEqual(result.data['count'], 1)
        result = self.client.patch(f'/api/events/{cat["id"]}/', {'review_status': 'reviewed'}, format='json')
        self.assertEqual(result.status_code, 200)
        self.assertEqual(self.client.get('/api/events/?review_status=reviewed').data['count'], 1)

    def test_date_filter_korean_timezone(self):
        self.create(captured_at='2026-11-30T16:00:00Z')
        self.assertEqual(self.client.get('/api/events/?date=2026-12-01').data['count'], 1)

    def test_invalid_filters(self):
        for query in ['date=bad', 'date=2026-02-31', 'class_name=person', 'review_status=all']:
            self.assertEqual(self.client.get('/api/events/?' + query).status_code, 400)

    def test_patch_restricts_fields(self):
        event = self.create()
        for patch in [{'title': 'tampered'}, {'review_status': 'other'}, {'review_status': 'reviewed', 'zone_id': 'x'}]:
            self.assertEqual(self.client.patch(f'/api/events/{event["id"]}/', patch, format='json').status_code, 400)

    def test_reject_invalid_metadata(self):
        for values in [{'confidence': -1}, {'confidence': 1.1}, {'confidence': 'nan'}, {'class_name': 'person'},
                       {'zone_id': '../../x'}, {'client_event_id': 'bad'}, {'captured_at': '2026-12-01T14:00:00'}]:
            self.assertEqual(self.client.post('/api/events/', self.payload(**values), format='multipart').status_code, 400)

    def test_reject_fake_image(self):
        data = self.payload(image=SimpleUploadedFile('fake.jpg', b'not an image', 'image/jpeg'))
        self.assertEqual(self.client.post('/api/events/', data, format='multipart').status_code, 400)

    def test_legacy_posts_alias_and_private_image(self):
        response = self.client.post('/api_root/Post/', {'title': '5579 수동 사진', 'text': 'hello', 'image': photo()}, format='multipart')
        self.assertEqual(response.status_code, 201)
        legacy = self.client.get('/api_root/Post/')
        self.assertIsInstance(legacy.data, list)
        self.assertEqual(legacy.data[0]['author'], self.user.pk)
        self.assertIn('created_date', legacy.data[0])
        self.assertEqual(self.client.get('/api/posts/').data['count'], 1)
        self.assertEqual(self.client.get(response.data['image_url']).status_code, 200)

    def test_no_public_media_route(self):
        event = self.create()
        obj = Event.objects.get(pk=event['id'])
        self.assertEqual(self.client.get('/private-unserved/' + obj.image.name).status_code, 404)

    def test_content_type_follows_image_content(self):
        upload = photo()
        upload.name = 'wrong-extension.png'
        event = self.create(image=upload)
        response = self.client.get(event['image_url'], HTTP_ACCEPT='image/*')
        self.assertEqual(response['Content-Type'], 'image/jpeg')
        response.close()

    def test_replacing_manual_photo_cleans_previous_file(self):
        from .models import Post
        response = self.client.post('/api/posts/', {'title': '5579 교체', 'image': photo()}, format='multipart')
        obj = Post.objects.get(pk=response.data['id'])
        storage, old_name = obj.image.storage, obj.image.name
        with self.captureOnCommitCallbacks(execute=True):
            updated = self.client.patch(f'/api/posts/{obj.pk}/', {'image': photo('blue')}, format='multipart')
        self.assertEqual(updated.status_code, 200)
        self.assertFalse(storage.exists(old_name))

    def test_web_token_login_gallery_and_review(self):
        event = self.create()
        self.client.credentials()
        self.assertEqual(self.client.get('/').status_code, 302)
        self.client.post('/login/', {'token': self.token.key})
        self.assertContains(self.client.get('/'), '5579 테스트')
        self.assertEqual(self.client.get(f'/events/{event["id"]}/image/').status_code, 200)
        self.client.post(f'/events/{event["id"]}/review/', {'review_status': 'reviewed'})
        self.assertEqual(Event.objects.get(pk=event['id']).review_status, 'reviewed')

    def test_web_inactive_key_rejected(self):
        self.user.is_active = False
        self.user.save()
        self.client.post('/login/', {'token': self.token.key})
        self.assertEqual(self.client.get('/').status_code, 302)

    def test_delete_cleans_file_after_commit(self):
        event = self.create()
        obj = Event.objects.get(pk=event['id'])
        storage, name = obj.image.storage, obj.image.name
        with self.captureOnCommitCallbacks(execute=True):
            result = self.client.delete(f'/api/events/{event["id"]}/')
        self.assertEqual(result.status_code, 204)
        self.assertFalse(storage.exists(name))

    def test_api_identity(self):
        self.assertEqual(self.client.get('/api/me/').data['username'], 'petlog5579')

    def test_web_csrf_required(self):
        csrf_client = APIClient(enforce_csrf_checks=True)
        self.assertEqual(csrf_client.post('/login/', {'token': self.token.key}).status_code, 403)
