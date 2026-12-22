from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from store import models as m
class Command(BaseCommand):
    help = 'Demo data dalta hai (owner/customer login ke sath)'
    def handle(self, *a, **kw):
        U = get_user_model()
        owner,_ = U.objects.get_or_create(username='demo_owner')
        owner.set_password('DemoOwner@123'); owner.save()
        cust,_ = U.objects.get_or_create(username='demo_customer')
        cust.set_password('DemoCustomer@123'); cust.save()
        store,_ = m.Store.objects.get_or_create(domain='demo.techagha.com', defaults={'owner':owner,'name':'Demo Store'})
        col,_ = m.Collection.objects.get_or_create(store=store, slug='featured', defaults={'title':'Featured'})
        prod,_ = m.Product.objects.get_or_create(store=store, slug='demo-kurta', defaults={
            'collection':col,'title':'Demo Kurta','description':'Demo product','price':'3500'})
        var,_ = m.Variant.objects.get_or_create(product=prod, sku='KURTA-M', defaults={'title':'Medium','price':'3500','stock':20})
        sec,_ = m.Section.objects.get_or_create(store=store, type='hero', defaults={'title':'Welcome','position':1})
        m.Block.objects.get_or_create(section=sec, type='heading', defaults={'text':'New Collection','position':1})
        menu,_ = m.Menu.objects.get_or_create(store=store, handle='main-menu', defaults={'title':'Main Menu'})
        m.MenuItem.objects.get_or_create(menu=menu, title='Home', defaults={'url':'/','position':1})
        m.ThemeSetting.objects.get_or_create(store=store, key='colors', defaults={'value':{'primary':'#7c3aed'}})
        m.Page.objects.get_or_create(store=store, slug='about', defaults={'title':'About Us','body':'Demo page'})
        m.BlogPost.objects.get_or_create(store=store, slug='welcome', defaults={'author':owner,'title':'Welcome','body':'Demo post'})
        cart,_ = m.Cart.objects.get_or_create(user=cust, store=store)
        m.CartItem.objects.get_or_create(cart=cart, variant=var, defaults={'quantity':2})
        m.Review.objects.get_or_create(product=prod, customer=cust, defaults={'rating':5,'text':'Bohat acha','approved':True})
        self.stdout.write(self.style.SUCCESS('Demo ready: demo_owner/DemoOwner@123, demo_customer/DemoCustomer@123'))
