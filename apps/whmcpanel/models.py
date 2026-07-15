from django.db import models

# Create your models here.


class Tblhosting(models.Model):
    userid = models.IntegerField()
    orderid = models.IntegerField()
    packageid = models.IntegerField()
    server = models.IntegerField()
    regdate = models.DateField()
    domain = models.TextField()
    paymentmethod = models.TextField()
    qty = models.PositiveIntegerField()
    firstpaymentamount = models.DecimalField(max_digits=16, decimal_places=2)
    amount = models.DecimalField(max_digits=16, decimal_places=2)
    billingcycle = models.TextField()
    nextduedate = models.DateField(blank=True, null=True)
    nextinvoicedate = models.DateField()
    termination_date = models.DateField()
    completed_date = models.DateField()
    domainstatus = models.CharField(max_length=10)
    username = models.TextField()
    password = models.TextField()
    notes = models.TextField()
    subscriptionid = models.TextField()
    promoid = models.IntegerField()
    promocount = models.IntegerField(blank=True, null=True)
    suspendreason = models.TextField()
    overideautosuspend = models.IntegerField()
    overidesuspenduntil = models.DateField()
    dedicatedip = models.TextField()
    assignedips = models.TextField()
    ns1 = models.TextField()
    ns2 = models.TextField()
    diskusage = models.IntegerField()
    disklimit = models.IntegerField()
    bwusage = models.IntegerField()
    bwlimit = models.IntegerField()
    lastupdate = models.DateTimeField()
    created_at = models.DateTimeField()
    updated_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'tblhosting'


class Tblproducts(models.Model):
    type = models.TextField()
    gid = models.IntegerField()
    name = models.TextField()
    slug = models.CharField(max_length=128)
    description = models.TextField()
    hidden = models.IntegerField()
    showdomainoptions = models.IntegerField()
    welcomeemail = models.IntegerField()
    stockcontrol = models.IntegerField()
    qty = models.IntegerField()
    proratabilling = models.IntegerField()
    proratadate = models.IntegerField()
    proratachargenextmonth = models.IntegerField()
    paytype = models.TextField()
    allowqty = models.IntegerField()
    subdomain = models.TextField()
    autosetup = models.TextField()
    servertype = models.TextField()
    servergroup = models.IntegerField()
    configoption1 = models.TextField()
    configoption2 = models.TextField()
    configoption3 = models.TextField()
    configoption4 = models.TextField()
    configoption5 = models.TextField()
    configoption6 = models.TextField()
    configoption7 = models.TextField()
    configoption8 = models.TextField()
    configoption9 = models.TextField()
    configoption10 = models.TextField()
    configoption11 = models.TextField()
    configoption12 = models.TextField()
    configoption13 = models.TextField()
    configoption14 = models.TextField()
    configoption15 = models.TextField()
    configoption16 = models.TextField()
    configoption17 = models.TextField()
    configoption18 = models.TextField()
    configoption19 = models.TextField()
    configoption20 = models.TextField()
    configoption21 = models.TextField()
    configoption22 = models.TextField()
    configoption23 = models.TextField()
    configoption24 = models.TextField()
    freedomain = models.TextField()
    freedomainpaymentterms = models.TextField()
    freedomaintlds = models.TextField()
    recurringcycles = models.IntegerField()
    autoterminatedays = models.IntegerField()
    autoterminateemail = models.IntegerField()
    configoptionsupgrade = models.IntegerField()
    billingcycleupgrade = models.TextField()
    upgradeemail = models.IntegerField()
    overagesenabled = models.CharField(max_length=10)
    overagesdisklimit = models.IntegerField()
    overagesbwlimit = models.IntegerField()
    overagesdiskprice = models.DecimalField(max_digits=6, decimal_places=4)
    overagesbwprice = models.DecimalField(max_digits=6, decimal_places=4)
    tax = models.IntegerField()
    affiliateonetime = models.IntegerField()
    affiliatepaytype = models.TextField()
    affiliatepayamount = models.DecimalField(max_digits=16, decimal_places=2)
    order = models.IntegerField()
    retired = models.IntegerField()
    is_featured = models.IntegerField()
    color = models.TextField()
    tagline = models.TextField()
    short_description = models.TextField()
    created_at = models.DateTimeField()
    updated_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'tblproducts'


class Tblservers(models.Model):
    id = models.AutoField(primary_key=True)
    name = models.TextField()
    ipaddress = models.TextField()
    assignedips = models.TextField()
    hostname = models.TextField()
    monthlycost = models.DecimalField(max_digits=16, decimal_places=2)
    noc = models.TextField()
    statusaddress = models.TextField()
    nameserver1 = models.TextField()
    nameserver1ip = models.TextField()
    nameserver2 = models.TextField()
    nameserver2ip = models.TextField()
    nameserver3 = models.TextField()
    nameserver3ip = models.TextField()
    nameserver4 = models.TextField()
    nameserver4ip = models.TextField()
    nameserver5 = models.TextField()
    nameserver5ip = models.TextField()
    maxaccounts = models.IntegerField()
    type = models.TextField()
    username = models.TextField()
    password = models.TextField()
    accesshash = models.TextField()
    secure = models.TextField()
    port = models.IntegerField(blank=True, null=True)
    active = models.IntegerField()
    disabled = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'tblservers'

    def __str__(self):
        return f'ID: {self.id} - {self.name} - {self.hostname}'


class Tblcreditcards(models.Model):
    pay_method_id = models.IntegerField()
    card_type = models.CharField(max_length=255)
    last_four = models.CharField(max_length=255)
    expiry_date = models.DateTimeField()
    card_data = models.TextField()
    created_at = models.DateTimeField()
    updated_at = models.DateTimeField()
    deleted_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'tblcreditcards'


class Tblpaymethods(models.Model):
    userid = models.IntegerField()
    description = models.CharField(max_length=255)
    contact_id = models.IntegerField()
    contact_type = models.CharField(max_length=255)
    payment_id = models.IntegerField()
    payment_type = models.CharField(max_length=255)
    gateway_name = models.CharField(max_length=255)
    order_preference = models.IntegerField()
    created_at = models.DateTimeField()
    updated_at = models.DateTimeField()
    deleted_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'tblpaymethods'


class Tblcancelrequests(models.Model):
    date = models.DateTimeField()
    relid = models.IntegerField()
    reason = models.TextField()
    type = models.TextField()
    created_at = models.DateTimeField()
    updated_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'tblcancelrequests'


class Tblpricing(models.Model):
    type = models.CharField(max_length=14)
    currency = models.IntegerField()
    relid = models.IntegerField()
    msetupfee = models.DecimalField(max_digits=16, decimal_places=2)
    qsetupfee = models.DecimalField(max_digits=16, decimal_places=2)
    ssetupfee = models.DecimalField(max_digits=16, decimal_places=2)
    asetupfee = models.DecimalField(max_digits=16, decimal_places=2)
    bsetupfee = models.DecimalField(max_digits=16, decimal_places=2)
    tsetupfee = models.DecimalField(max_digits=16, decimal_places=2)
    monthly = models.DecimalField(max_digits=16, decimal_places=2)
    quarterly = models.DecimalField(max_digits=16, decimal_places=2)
    semiannually = models.DecimalField(max_digits=16, decimal_places=2)
    annually = models.DecimalField(max_digits=16, decimal_places=2)
    biennially = models.DecimalField(max_digits=16, decimal_places=2)
    triennially = models.DecimalField(max_digits=16, decimal_places=2)

    class Meta:
        managed = False
        db_table = 'tblpricing'


class Tbldomainpricing(models.Model):
    extension = models.TextField()
    dnsmanagement = models.IntegerField()
    emailforwarding = models.IntegerField()
    idprotection = models.IntegerField()
    eppcode = models.IntegerField()
    autoreg = models.TextField()
    order = models.IntegerField()
    group = models.CharField(max_length=5)
    grace_period = models.IntegerField()
    grace_period_fee = models.DecimalField(max_digits=16, decimal_places=2)
    redemption_grace_period = models.IntegerField()
    redemption_grace_period_fee = models.DecimalField(
        max_digits=16, decimal_places=2)
    created_at = models.DateTimeField()
    updated_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'tbldomainpricing'


class Tbldomains(models.Model):
    userid = models.IntegerField()
    orderid = models.IntegerField()
    type = models.CharField(max_length=8)
    registrationdate = models.DateField()
    domain = models.TextField()
    firstpaymentamount = models.DecimalField(max_digits=16, decimal_places=2)
    recurringamount = models.DecimalField(max_digits=16, decimal_places=2)
    registrar = models.TextField()
    registrationperiod = models.IntegerField()
    expirydate = models.DateField(blank=True, null=True)
    subscriptionid = models.TextField()
    promoid = models.IntegerField()
    status = models.CharField(max_length=20)
    nextduedate = models.DateField()
    nextinvoicedate = models.DateField()
    additionalnotes = models.TextField()
    paymentmethod = models.TextField()
    dnsmanagement = models.IntegerField()
    emailforwarding = models.IntegerField()
    idprotection = models.IntegerField()
    is_premium = models.IntegerField(blank=True, null=True)
    donotrenew = models.IntegerField()
    reminders = models.TextField()
    synced = models.IntegerField()
    created_at = models.DateTimeField()
    updated_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'tbldomains'


class Tblcustomfields(models.Model):
    type = models.TextField()
    relid = models.IntegerField()
    fieldname = models.TextField()
    fieldtype = models.TextField()
    description = models.TextField()
    fieldoptions = models.TextField()
    regexpr = models.TextField()
    adminonly = models.TextField()
    required = models.TextField()
    showorder = models.TextField()
    showinvoice = models.TextField()
    sortorder = models.IntegerField()
    created_at = models.DateTimeField()
    updated_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'tblcustomfields'


class Tblcustomfieldsvalues(models.Model):
    fieldid = models.IntegerField()
    relid = models.IntegerField()
    value = models.TextField()
    created_at = models.DateTimeField()
    updated_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'tblcustomfieldsvalues'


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

    class Meta:
        managed = False
        db_table = 'tblaffiliates'


class Tblinvoices(models.Model):
    userid = models.IntegerField()
    invoicenum = models.TextField()
    date = models.DateField(blank=True, null=True)
    duedate = models.DateField(blank=True, null=True)
    datepaid = models.DateTimeField()
    last_capture_attempt = models.DateTimeField()
    date_refunded = models.DateTimeField()
    date_cancelled = models.DateTimeField()
    subtotal = models.DecimalField(max_digits=16, decimal_places=2)
    credit = models.DecimalField(max_digits=16, decimal_places=2)
    tax = models.DecimalField(max_digits=16, decimal_places=2)
    tax2 = models.DecimalField(max_digits=16, decimal_places=2)
    total = models.DecimalField(max_digits=16, decimal_places=2)
    taxrate = models.DecimalField(max_digits=10, decimal_places=3)
    taxrate2 = models.DecimalField(max_digits=10, decimal_places=3)
    status = models.TextField()
    paymentmethod = models.TextField()
    paymethodid = models.PositiveIntegerField(blank=True, null=True)
    notes = models.TextField()
    created_at = models.DateTimeField()
    updated_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'tblinvoices'


class Tblorders(models.Model):
    ordernum = models.BigIntegerField()
    userid = models.IntegerField()
    contactid = models.IntegerField()
    requestor_id = models.PositiveIntegerField()
    admin_requestor_id = models.PositiveIntegerField()
    date = models.DateTimeField()
    nameservers = models.TextField()
    transfersecret = models.TextField()
    renewals = models.TextField()
    promocode = models.TextField()
    promotype = models.TextField()
    promovalue = models.TextField()
    orderdata = models.TextField()
    amount = models.DecimalField(max_digits=16, decimal_places=2)
    paymentmethod = models.TextField()
    invoiceid = models.IntegerField()
    status = models.TextField()
    ipaddress = models.TextField()
    fraudmodule = models.TextField()
    fraudoutput = models.TextField()
    notes = models.TextField()

    class Meta:
        managed = False
        db_table = 'tblorders'


class Tblticketdepartments(models.Model):
    name = models.TextField()
    description = models.TextField()
    email = models.TextField()
    clientsonly = models.TextField()
    piperepliesonly = models.TextField()
    noautoresponder = models.TextField()
    hidden = models.TextField()
    order = models.IntegerField()
    host = models.TextField()
    port = models.TextField()
    login = models.TextField()
    password = models.TextField()
    mail_auth_config = models.TextField(blank=True, null=True)
    feedback_request = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'tblticketdepartments'