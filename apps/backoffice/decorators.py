from django.contrib.auth.decorators import user_passes_test
from django.shortcuts import redirect

def admin_required(function):
    
    def check_admin(user):
        return user.is_superuser  
    
    decorator = user_passes_test(check_admin, login_url='/gpow-admin/login')
    return decorator(function)
