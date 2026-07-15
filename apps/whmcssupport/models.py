from django.db import models

# Create your models here.


class Tblknowledgebase(models.Model):
    title = models.TextField()
    article = models.TextField()
    views = models.IntegerField()
    useful = models.IntegerField()
    votes = models.IntegerField()
    private = models.TextField()
    order = models.IntegerField()
    parentid = models.IntegerField()
    language = models.TextField()

    class Meta:
        managed = False
        db_table = 'tblknowledgebase'


class TblknowledgebaseImages(models.Model):
    filename = models.CharField(max_length=128)
    original_name = models.CharField(max_length=128)
    created_at = models.DateTimeField()
    updated_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'tblknowledgebase_images'


class Tblknowledgebasecats(models.Model):
    parentid = models.IntegerField()
    name = models.TextField()
    description = models.TextField()
    hidden = models.TextField()
    catid = models.IntegerField()
    language = models.TextField()

    class Meta:
        managed = False
        db_table = 'tblknowledgebasecats'


class Tblknowledgebaselinks(models.Model):
    categoryid = models.IntegerField()
    articleid = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'tblknowledgebaselinks'


class Tblknowledgebasetags(models.Model):
    articleid = models.IntegerField()
    tag = models.CharField(max_length=64)

    class Meta:
        managed = False
        db_table = 'tblknowledgebasetags'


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


class Tbltickets(models.Model):
    tid = models.CharField(max_length=128, blank=True, null=True)
    did = models.IntegerField()
    userid = models.IntegerField()
    contactid = models.IntegerField()
    requestor_id = models.PositiveIntegerField()
    name = models.TextField()
    email = models.TextField()
    cc = models.TextField()
    c = models.TextField()
    ipaddress = models.CharField(max_length=64, blank=True, null=True)
    date = models.DateTimeField()
    title = models.TextField()
    message = models.TextField()
    status = models.CharField(max_length=64)
    urgency = models.TextField()
    admin = models.TextField()
    attachment = models.TextField()
    attachments_removed = models.IntegerField()
    lastreply = models.DateTimeField()
    flag = models.IntegerField()
    clientunread = models.IntegerField()
    adminunread = models.TextField()
    replyingadmin = models.IntegerField()
    replyingtime = models.DateTimeField()
    service = models.TextField()
    merged_ticket_id = models.IntegerField()
    editor = models.CharField(max_length=8)
    updated_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'tbltickets'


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

class Tblpromotions(models.Model):
    code = models.TextField()
    type = models.TextField()
    recurring = models.IntegerField(blank=True, null=True)
    value = models.DecimalField(max_digits=16, decimal_places=2)
    cycles = models.TextField()
    appliesto = models.TextField()
    requires = models.TextField()
    requiresexisting = models.IntegerField()
    startdate = models.DateField()
    expirationdate = models.DateField(blank=True, null=True)
    maxuses = models.IntegerField()
    uses = models.IntegerField()
    lifetimepromo = models.IntegerField()
    applyonce = models.IntegerField()
    newsignups = models.IntegerField()
    existingclient = models.IntegerField()
    onceperclient = models.IntegerField()
    recurfor = models.IntegerField()
    upgrades = models.IntegerField()
    upgradeconfig = models.TextField()
    notes = models.TextField()

    class Meta:
        managed = False
        db_table = 'tblpromotions'
