from django.db import models

# Create your models here.


class TbluserInvites(models.Model):
    token = models.CharField(max_length=100)
    email = models.CharField(max_length=255)
    client_id = models.PositiveIntegerField()
    invited_by = models.PositiveIntegerField()
    invited_by_admin = models.IntegerField()
    permissions = models.TextField(blank=True, null=True)
    accepted_at = models.DateTimeField(blank=True, null=True)
    created_at = models.DateTimeField(blank=True, null=True)
    updated_at = models.DateTimeField(blank=True, null=True)
    deleted_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'tbluser_invites'


class Tblclients(models.Model):
    uuid = models.CharField(max_length=255)
    firstname = models.TextField()
    lastname = models.TextField()
    companyname = models.TextField()
    email = models.TextField()
    address1 = models.TextField()
    address2 = models.TextField()
    city = models.TextField()
    state = models.TextField()
    postcode = models.TextField()
    country = models.TextField()
    phonenumber = models.TextField()
    tax_id = models.CharField(max_length=128)
    password = models.TextField()
    authmodule = models.TextField()
    authdata = models.TextField()
    currency = models.IntegerField()
    defaultgateway = models.TextField()
    credit = models.DecimalField(max_digits=16, decimal_places=2)
    taxexempt = models.IntegerField()
    latefeeoveride = models.IntegerField()
    overideduenotices = models.IntegerField()
    separateinvoices = models.IntegerField()
    disableautocc = models.IntegerField()
    datecreated = models.DateField()
    notes = models.TextField()
    billingcid = models.IntegerField()
    securityqid = models.IntegerField()
    securityqans = models.TextField()
    groupid = models.IntegerField()
    cardtype = models.CharField(max_length=255)
    cardlastfour = models.TextField()
    cardnum = models.TextField()
    startdate = models.TextField()
    expdate = models.TextField()
    issuenumber = models.TextField()
    bankname = models.TextField()
    banktype = models.TextField()
    bankcode = models.TextField()
    bankacct = models.TextField()
    gatewayid = models.TextField()
    lastlogin = models.DateTimeField(blank=True, null=True)
    ip = models.TextField()
    host = models.TextField()
    status = models.CharField(max_length=8)
    language = models.TextField()
    pwresetkey = models.TextField()
    emailoptout = models.IntegerField()
    marketing_emails_opt_in = models.PositiveIntegerField()
    overrideautoclose = models.IntegerField()
    allow_sso = models.IntegerField()
    email_verified = models.IntegerField()
    email_preferences = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField()
    updated_at = models.DateTimeField()
    pwresetexpiry = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'tblclients'


class TblusersClients(models.Model):
    auth_user_id = models.PositiveIntegerField()
    client_id = models.PositiveIntegerField()
    invite_id = models.PositiveIntegerField()
    owner = models.PositiveIntegerField()
    permissions = models.TextField(blank=True, null=True)
    last_login = models.DateTimeField(blank=True, null=True)
    created_at = models.DateTimeField(blank=True, null=True)
    updated_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'tblusers_clients'
        unique_together = (('auth_user_id', 'client_id'),)


class Tblusers(models.Model):
    first_name = models.CharField(max_length=255)
    last_name = models.CharField(max_length=255)
    email = models.CharField(unique=True, max_length=255)
    password = models.CharField(max_length=255)
    language = models.CharField(max_length=32)
    second_factor = models.CharField(max_length=255)
    second_factor_config = models.TextField(blank=True, null=True)
    remember_token = models.CharField(max_length=100)
    reset_token = models.CharField(max_length=255)
    security_question_id = models.PositiveIntegerField()
    security_question_answer = models.CharField(max_length=255)
    last_ip = models.CharField(max_length=64)
    last_hostname = models.CharField(max_length=255)
    last_login = models.DateTimeField(blank=True, null=True)
    email_verification_token = models.CharField(max_length=100)
    email_verification_token_expiry = models.DateTimeField(
        blank=True, null=True)
    email_verified_at = models.DateTimeField(blank=True, null=True)
    reset_token_expiry = models.DateTimeField(blank=True, null=True)
    created_at = models.DateTimeField(blank=True, null=True)
    updated_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'tblusers'


class Tblaffiliates(models.Model):
    date = models.DateField(blank=True, null=True)
    clientid = models.IntegerField()
    visitors = models.IntegerField()
    paytype = models.TextField()
    payamount = models.DecimalField(max_digits=16, decimal_places=2)
    onetime = models.IntegerField()
    balance = models.DecimalField(max_digits=16, decimal_places=2)
    withdrawn = models.DecimalField(max_digits=16, decimal_places=2)
    created_at = models.DateTimeField()
    updated_at = models.DateTimeField()
    id = models.IntegerField(primary_key=True)

    class Meta:
        managed = False
        db_table = 'tblaffiliates'


class TblaffiliatesHits(models.Model):
    affiliate_id = models.PositiveIntegerField()
    referrer_id = models.PositiveIntegerField()
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'tblaffiliates_hits'


class TblaffiliatesReferrers(models.Model):
    affiliate_id = models.PositiveIntegerField()
    referrer = models.CharField(max_length=500)
    created_at = models.DateTimeField()
    updated_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'tblaffiliates_referrers'


class Tblaffiliateshistory(models.Model):
    affiliateid = models.IntegerField()
    date = models.DateField()
    affaccid = models.IntegerField()
    invoice_id = models.PositiveIntegerField()
    description = models.TextField()
    amount = models.DecimalField(max_digits=16, decimal_places=2)
    created_at = models.DateTimeField()
    updated_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'tblaffiliateshistory'


class Tblaffiliateswithdrawals(models.Model):
    affiliateid = models.IntegerField()
    date = models.DateField()
    amount = models.DecimalField(max_digits=16, decimal_places=2)
    created_at = models.DateTimeField()
    updated_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'tblaffiliateswithdrawals'


class Tblaffiliatespending(models.Model):
    affaccid = models.IntegerField()
    invoice_id = models.PositiveIntegerField()
    amount = models.DecimalField(max_digits=16, decimal_places=2)
    clearingdate = models.DateField()
    created_at = models.DateTimeField()
    updated_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'tblaffiliatespending'


class Tblaffiliatesaccounts(models.Model):
    affiliateid = models.IntegerField()
    relid = models.IntegerField()
    lastpaid = models.DateField()
    created_at = models.DateTimeField()
    updated_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'tblaffiliatesaccounts'


class Tbladdons(models.Model):
    packages = models.TextField()
    name = models.TextField()
    description = models.TextField()
    billingcycle = models.TextField()
    allowqty = models.PositiveIntegerField()
    tax = models.IntegerField()
    showorder = models.IntegerField()
    hidden = models.IntegerField()
    retired = models.IntegerField()
    downloads = models.TextField()
    autoactivate = models.TextField()
    suspendproduct = models.IntegerField()
    welcomeemail = models.IntegerField()
    type = models.CharField(max_length=16)
    module = models.CharField(max_length=32)
    server_group_id = models.IntegerField()
    prorate = models.IntegerField()
    weight = models.IntegerField()
    autolinkby = models.TextField()
    created_at = models.DateTimeField()
    updated_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'tbladdons'


class Tbldomainsadditionalfields(models.Model):
    domainid = models.IntegerField()
    name = models.TextField()
    value = models.TextField()
    created_at = models.DateTimeField()
    updated_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'tbldomainsadditionalfields'
