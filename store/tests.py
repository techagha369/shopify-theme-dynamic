import json
from django.contrib.auth import get_user_model
from django.test import TestCase, Client
from . import models as m
U = get_user_model()

class Base(TestCase):
    def setUp(self):
        self.owner = U.objects.create_user('owner', password='OwnerPass@123')
        self.owner2 = U.objects.create_user('owner2', password='OwnerPass@123')
        self.cust = U.objects.create_user('cust', password='CustPass@123')
        self.cust2 = U.objects.create_user('cust2', password='CustPass@123')
        self.store = m.Store.objects.create(owner=self.owner, name='S1', domain='s1.test')
        self.store2 = m.Store.objects.create(owner=self.owner2, name='S2', domain='s2.test')
        self.col = m.Collection.objects.create(store=self.store, title='C', slug='c')
        self.prod = m.Product.objects.create(store=self.store, collection=self.col, title='P', slug='p', price='100')
        self.var = m.Variant.objects.create(product=self.prod, title='M', sku='SKU1', price='100', stock=5)
        self.sec = m.Section.objects.create(store=self.store, type='hero', title='H')
        self.menu = m.Menu.objects.create(store=self.store, title='Main', handle='main')
    def login(self, u): self.client.force_login(u)
    def post(self, url, data): return self.client.post(url, json.dumps(data), content_type='application/json')
    def put(self, url, data): return self.client.put(url, json.dumps(data), content_type='application/json')

class CrudEveryModule(Base):
    def test_create_read_update_delete_each_module(self):
        self.login(self.owner)
        cases = [
          ('collections', {'store':self.store.id,'title':'New','slug':'new'}),
          ('products', {'store':self.store.id,'title':'NP','slug':'np','price':'50'}),
          ('variants', {'product':self.prod.id,'title':'L','sku':'SKU2','price':'110','stock':3}),
          ('sections', {'store':self.store.id,'type':'rich-text','title':'RT'}),
          ('blocks', {'section':self.sec.id,'type':'heading','text':'Hello'}),
          ('menus', {'store':self.store.id,'title':'Footer','handle':'footer'}),
          ('menu-items', {'menu':self.menu.id,'title':'Home','url':'/'}),
          ('theme-settings', {'store':self.store.id,'key':'colors','value':{'primary':'#000'}}),
          ('pages', {'store':self.store.id,'title':'About','slug':'about','body':'x'}),
          ('blog-posts', {'store':self.store.id,'title':'Post','slug':'post','body':'x'}),
        ]
        for module, data in cases:
            r = self.post(f'/api/{module}/', data)
            self.assertEqual(r.status_code, 201, (module, r.content))
            oid = r.json()['id']
            self.assertEqual(self.client.get(f'/api/{module}/{oid}/').status_code, 200, module)
            self.assertEqual(self.client.get(f'/api/{module}/?search=').json()['count'],
                             self.client.get(f'/api/{module}/').json()['count'], module)
            upd = dict(data); 
            if 'title' in upd: upd['title'] = upd['title'] + ' Updated'
            r = self.put(f'/api/{module}/{oid}/', upd)
            self.assertEqual(r.status_code, 200, (module, r.content))
            self.assertEqual(self.client.delete(f'/api/{module}/{oid}/').status_code, 200, module)
            self.assertEqual(self.client.get(f'/api/{module}/{oid}/').status_code, 404, module)

    def test_cart_review_contact_crud(self):
        self.login(self.cust)
        r = self.post('/api/carts/', {'store':self.store.id}); self.assertEqual(r.status_code, 201, r.content)
        cart_id = r.json()['id']
        r = self.post('/api/cart-items/', {'cart':cart_id,'variant':self.var.id,'quantity':2})
        self.assertEqual(r.status_code, 201, r.content); item_id = r.json()['id']
        # Total hamesha saved data ke barabar
        self.assertEqual(self.client.get(f'/api/carts/{cart_id}/').json()['total'], '200.00')
        self.put(f'/api/cart-items/{item_id}/', {'cart':cart_id,'variant':self.var.id,'quantity':3})
        self.assertEqual(self.client.get(f'/api/carts/{cart_id}/').json()['total'], '300.00')
        r = self.post('/api/reviews/', {'product':self.prod.id,'rating':5,'text':'Great'})
        self.assertEqual(r.status_code, 201, r.content)
        r = self.post('/api/contact-messages/', {'store':self.store.id,'name':'A','email':'a@test.com','message':'Hi'})
        self.assertEqual(r.status_code, 201, r.content)
        self.login(self.owner)
        self.assertEqual(self.client.get('/api/contact-messages/').json()['count'], 1)

    def test_search_filter_sort_pagination(self):
        for i in range(5):
            m.Product.objects.create(store=self.store, title=f'Item {i}', slug=f'item-{i}', price=str(10+i))
        d = self.client.get('/api/products/?search=Item&sort=price&page_size=2&page=1').json()
        self.assertEqual(d['count'], 5); self.assertEqual(len(d['results']), 2)
        self.assertEqual(d['results'][0]['price'], '10.00')
        d = self.client.get(f'/api/products/?store={self.store.id}').json()
        self.assertEqual(d['count'], 6)

class IsolationAndSecurity(Base):
    def test_other_owner_cannot_write(self):
        self.login(self.owner2)
        r = self.post('/api/products/', {'store':self.store.id,'title':'Hack','slug':'hack','price':'1'})
        self.assertEqual(r.status_code, 403)
        r = self.put(f'/api/products/{self.prod.id}/', {'store':self.store.id,'title':'Hack','slug':'p','price':'1'})
        self.assertEqual(r.status_code, 403)
        self.assertEqual(self.client.delete(f'/api/products/{self.prod.id}/').status_code, 403)
        self.prod.refresh_from_db(); self.assertEqual(self.prod.title, 'P')

    def test_customer_sees_only_own_cart_and_reviews(self):
        cart = m.Cart.objects.create(user=self.cust, store=self.store)
        m.Review.objects.create(product=self.prod, customer=self.cust, rating=4, text='mine')
        self.login(self.cust2)
        self.assertEqual(self.client.get('/api/carts/').json()['count'], 0)
        self.assertEqual(self.client.get(f'/api/carts/{cart.id}/').status_code, 404)
        self.assertEqual(self.client.get('/api/reviews/').json()['count'], 0)  # unapproved, doosre ka

    def test_unpublished_hidden_from_public(self):
        m.Product.objects.create(store=self.store, title='Secret', slug='secret', price='9', published=False)
        titles = [r['title'] for r in self.client.get('/api/products/').json()['results']]
        self.assertNotIn('Secret', titles)
        self.login(self.owner)
        titles = [r['title'] for r in self.client.get('/api/products/').json()['results']]
        self.assertIn('Secret', titles)

    def test_validation_and_constraints(self):
        self.login(self.owner)
        r = self.post('/api/products/', {'store':self.store.id,'title':'Bad','slug':'p','price':'-5'})
        self.assertEqual(r.status_code, 400)  # duplicate slug / negative price
        self.login(self.cust)
        r = self.post('/api/reviews/', {'product':self.prod.id,'rating':9,'text':'x'})
        self.assertEqual(r.status_code, 400)

    def test_login_rate_limit_and_dashboard_totals(self):
        c = Client()
        for _ in range(5):
            c.post('/api/auth/login/', json.dumps({'username':'owner','password':'wrong'}), content_type='application/json')
        r = c.post('/api/auth/login/', json.dumps({'username':'owner','password':'wrong'}), content_type='application/json')
        self.assertEqual(r.status_code, 429)
        self.login(self.owner)
        d = self.client.get('/api/dashboard/').json()
        self.assertEqual(d['products'], m.Product.objects.filter(store__owner=self.owner).count())
        self.assertEqual(d['stores'], 1)
