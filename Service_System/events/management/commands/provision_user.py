import os
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from rest_framework.authtoken.models import Token

class Command(BaseCommand):
    help = 'Create a user using PETLOG_DEMO_PASSWORD. Token is written only to --token-file.'

    def add_arguments(self, parser):
        parser.add_argument('username')
        parser.add_argument('--token-file', required=True)

    def handle(self, *args, **options):
        password = os.getenv('PETLOG_DEMO_PASSWORD', '')
        if len(password) < 12:
            raise CommandError('PETLOG_DEMO_PASSWORD must contain at least 12 characters.')
        user, created = get_user_model().objects.get_or_create(username=options['username'])
        if created:
            user.set_password(password)
            user.save()
        token, _ = Token.objects.get_or_create(user=user)
        descriptor = os.open(options['token_file'], os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, 'w') as file:
            file.write(token.key + '\n')
        self.stdout.write(f'User {user.username} ready. Token saved privately (never printed).')
