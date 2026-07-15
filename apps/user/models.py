import uuid
from django.db import models
from django.contrib.auth.models import AbstractBaseUser, UserManager, PermissionsMixin
from django.db import models, IntegrityError
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from django.contrib.auth.validators import UnicodeUsernameValidator
from django.db.models import Subquery, OuterRef, F
from apps.whmcsuser.models import TbluserInvites, Tblusers, TblusersClients, Tblclients

# Create your models here.


class CustomizedUserManager(UserManager):
    def get_user_by_cognito_id(self, cognito_id):
        try:
            return self.get(cognito_id=cognito_id)
        except self.model.DoesNotExist:
            return None

    def create_user_from_cognito_payload(self, payload):
        cognito_id = payload['sub']
        email = payload['email']

        try:
            user = self.create(
                cognito_id=cognito_id,
                email=email,
                username=email,
                is_active=True
            )
            return user
        except IntegrityError:
            return None

    def get_or_create_for_cognito(self, payload):
        cognito_id = payload['sub']

        # try to attach cognito_user register with userid and client_id whmcs register
        def update_user(user):
            try:
                whmcs_user = Tblusers.objects.filter(
                    email=user.email).annotate(client_id=Subquery(
                        TblusersClients.objects.filter(
                            auth_user_id=OuterRef('id'), owner=1).values('client_id')[:1]
                    )).annotate(
                        userid=F('id')
                ).values('userid', 'client_id')[:1]

                user.userid = whmcs_user[0]['userid']
                user.client_id = whmcs_user[0]['client_id']

                return user
            except Exception as e:
                return user

        # try to get cognito user by cognito_id
        user = self.get_user_by_cognito_id(cognito_id)
        if user:
            updated_user = update_user(user)
            return updated_user

        # if user is not found, try to create him
        user = self.create_user_from_cognito_payload(payload)
        if user:
            updated_user = update_user(user)
            return updated_user

        return None


class CognitoUser(AbstractBaseUser, PermissionsMixin):
    username_validator = UnicodeUsernameValidator()

    username = models.CharField(
        'username',
        max_length=150,
        unique=True,
        help_text='Required. 150 characters or fewer. Letters, digits and @/./+/-/_ only.',
        validators=[username_validator],
        error_messages={
            'unique': "A user with that username already exists.",
        },
    )
    first_name = models.CharField('first name', max_length=30, blank=True)
    last_name = models.CharField('last name', max_length=150, blank=True)
    email = models.EmailField('email address', blank=True)
    is_staff = models.BooleanField(
        'staff status',
        default=False,
        help_text='Designates whether the user can log into this admin site.',
    )
    is_active = models.BooleanField(
        'active',
        default=True,
        help_text=(
            'Designates whether this user should be treated as active. '
            'Unselect this instead of deleting accounts.'
        ),
    )
    date_joined = models.DateTimeField('date joined', default=timezone.now)

    EMAIL_FIELD = 'email'
    USERNAME_FIELD = 'username'
    REQUIRED_FIELDS = ['email']

    cognito_id = models.UUIDField(
        primary_key=True, default=uuid.uuid4, editable=False)
    objects = CustomizedUserManager()
