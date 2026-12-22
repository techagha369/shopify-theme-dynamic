import json, os
from django.contrib.auth import authenticate, login, logout, get_user_model
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import transaction, IntegrityError
from django.db.models import Q, Count, Sum, Avg
from django.http import JsonResponse
from django.shortcuts import render, get_object_or_404
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import ensure_csrf_cookie
from . import models as m

User = get_user_model()

# Har module: model, likhne wale fields, search fields, store tak rasta
MODULES = {
 'stores':       dict(model=m.Store, fields=['name','domain','currency'], search=['name','domain'], store_path=None, owner_field='owner'),
 'products':     dict(model=m.Product, fields=['store','collection','title','slug','description','price','published'], search=['title','description','slug'], store_path='store'),
 'collections':  dict(model=m.Collection, fields=['store','title','slug','description','published'], search=['title','description'], store_path='store'),
 'variants':     dict(model=m.Variant, fields=['product','title','sku','price','stock'], search=['title','sku'], store_path='product__store'),
 'carts':        dict(model=m.Cart, fields=['store'], search=[], store_path='store', own='user'),
 'cart-items':   dict(model=m.CartItem, fields=['cart','variant','quantity'], search=[], store_path='cart__store', own='cart__user'),
 'sections':     dict(model=m.Section, fields=['store','type','title','position','settings','published'], search=['type','title'], store_path='store'),
 'blocks':       dict(model=m.Block, fields=['section','type','text','position','settings'], search=['type','text'], store_path='section__store'),
 'menus':        dict(model=m.Menu, fields=['store','title','handle'], search=['title','handle'], store_path='store'),
 'menu-items':   dict(model=m.MenuItem, fields=['menu','parent','title','url','position'], search=['title','url'], store_path='menu__store'),
 'theme-settings':dict(model=m.ThemeSetting, fields=['store','key','value'], search=['key'], store_path='store'),
 'pages':        dict(model=m.Page, fields=['store','title','slug','body','published'], search=['title','body'], store_path='store'),
 'blog-posts':   dict(model=m.BlogPost, fields=['store','title','slug','body','published'], search=['title','body'], store_path='store'),
 'reviews':      dict(model=m.Review, fields=['product','rating','text'], search=['text'], store_path='product__store', own='customer'),
 'contact-messages':dict(model=m.ContactMessage, fields=['store','name','email','message','is_read'], search=['name','email','message'], store_path='store'),
}
PUBLIC_READ = {'products','collections','variants','sections','blocks','menus','menu-items','theme-settings','pages','blog-posts','reviews','stores'}

def body(request):
    try: return json.loads(request.body or '{}')
    except json.JSONDecodeError: return {}

def serialize(obj, cfg):
    out = {'id': obj.id, 'created_at': obj.created_at.isoformat()}
    for f in cfg['fields'] + (['owner'] if 'owner_field' in cfg else []):
        v = getattr(obj, f + '_id', None) if f in ('store','collection','product','cart','variant','section','menu','parent','owner') else getattr(obj, f, None)
        out[f] = str(v) if hasattr(v, 'quantize') else v
    if isinstance(obj, m.Cart):
        out['total'] = str(obj.total)
        out['items'] = [{'id':i.id,'variant':i.variant_id,'quantity':i.quantity,'line_total':str(i.variant.price*i.quantity)} for i in obj.items.select_related('variant')]
    return out

def store_of(obj, cfg):
    if isinstance(obj, m.Store): return obj
    path = cfg['store_path'].split('__'); cur = obj
    for p in path: cur = getattr(cur, p)
    return cur

def can_write(request, obj, cfg, module):
    u = request.user
    if not u.is_authenticated: return False
    if u.is_superuser: return True
    if module == 'stores': return obj.owner_id == u.id
    if module in ('carts','cart-items'):
        owner = obj.user_id if module=='carts' else obj.cart.user_id
        return owner == u.id
    if module == 'reviews':
        return obj.customer_id == u.id or store_of(obj, cfg).owner_id == u.id
    if module == 'contact-messages':
        return store_of(obj, cfg).owner_id == u.id
    return store_of(obj, cfg).owner_id == u.id

def visible_qs(request, cfg, module):
    qs = cfg['model'].objects.all()
    u = request.user
    if u.is_superuser: return qs
    if module == 'stores':
        return qs if u.is_authenticated else qs
    if module in ('carts','cart-items','reviews'):
        if not u.is_authenticated: return qs.none()
        if module == 'reviews':
            return qs.filter(Q(customer=u) | Q(approved=True) | Q(product__store__owner=u))
        own = 'user' if module=='carts' else 'cart__user'
        return qs.filter(**{own: u})
    if module == 'contact-messages':
        return qs.filter(store__owner=u) if u.is_authenticated else qs.none()
    # Baqi: published sab ko, unpublished sirf owner ko
    if 'published' in cfg['fields']:
        q = Q(published=True)
        if u.is_authenticated: q |= Q(**{cfg['store_path']+'__owner': u})
        return qs.filter(q)
    return qs

def clean_payload(data, cfg):
    out = {}
    for f in cfg['fields']:
        if f in data: out[f + '_id' if f in ('store','collection','product','cart','variant','section','menu','parent') else f] = data[f]
    return out

@require_http_methods(['GET','POST'])
def api_list(request, module):
    cfg = MODULES.get(module)
    if not cfg: return JsonResponse({'error':'Unknown module'}, status=404)
    if request.method == 'GET':
        qs = visible_qs(request, cfg, module)
        q = request.GET.get('search','').strip()
        if q and cfg['search']:
            cond = Q()
            for f in cfg['search']: cond |= Q(**{f+'__icontains': q})
            qs = qs.filter(cond)
        for key, val in request.GET.items():
            if key in ('search','sort','page','page_size'): continue
            if key in cfg['fields'] or key in ('store','product','collection','section','menu','cart'):
                qs = qs.filter(**{key: val})
        sort = request.GET.get('sort','-created_at')
        allowed = {'created_at','-created_at','id','-id'} | set(cfg['fields']) | {'-'+f for f in cfg['fields']}
        if sort in allowed: qs = qs.order_by(sort)
        page = Paginator(qs, min(int(request.GET.get('page_size',20) or 20), 100)).get_page(request.GET.get('page',1))
        return JsonResponse({'count': page.paginator.count, 'page': page.number,
                             'pages': page.paginator.num_pages,
                             'results': [serialize(o, cfg) for o in page]})
    # POST create
    data = body(request)
    if module != 'contact-messages' and not request.user.is_authenticated:
        return JsonResponse({'error':'Login required'}, status=401)
    try:
        with transaction.atomic():
            obj = cfg['model'](**clean_payload(data, cfg))
            if module == 'stores': obj.owner = request.user
            if module == 'carts': obj.user = request.user
            if module == 'reviews': obj.customer = request.user
            if module == 'blog-posts': obj.author = request.user
            obj.full_clean(exclude=['image'] if module=='products' else None)
            # Permission: pehle object banao (save nahi), phir check, phir save
            if module != 'contact-messages' and not can_write(request, obj, cfg, module):
                return JsonResponse({'error':'Permission denied: ye aap ka store/data nahi'}, status=403)
            obj.save()
    except ValidationError as e:
        return JsonResponse({'error': e.message_dict}, status=400)
    except (IntegrityError, ValueError, TypeError) as e:
        return JsonResponse({'error': str(e)}, status=400)
    return JsonResponse(serialize(obj, cfg), status=201)

@require_http_methods(['GET','PUT','PATCH','DELETE'])
def api_detail(request, module, pk):
    cfg = MODULES.get(module)
    if not cfg: return JsonResponse({'error':'Unknown module'}, status=404)
    obj = get_object_or_404(visible_qs(request, cfg, module), pk=pk)
    if request.method == 'GET': return JsonResponse(serialize(obj, cfg))
    if not can_write(request, obj, cfg, module):
        return JsonResponse({'error':'Permission denied'}, status=403)
    if request.method == 'DELETE':
        with transaction.atomic(): obj.delete()
        return JsonResponse({'deleted': True})
    try:
        with transaction.atomic():
            for k, v in clean_payload(body(request), cfg).items(): setattr(obj, k, v)
            obj.full_clean(exclude=['image'] if module=='products' else None)
            if not can_write(request, obj, cfg, module):
                return JsonResponse({'error':'Permission denied'}, status=403)
            obj.save()
    except ValidationError as e:
        return JsonResponse({'error': e.message_dict}, status=400)
    except (IntegrityError, ValueError, TypeError) as e:
        return JsonResponse({'error': str(e)}, status=400)
    return JsonResponse(serialize(obj, cfg))

# ---------- Auth (rate limit ke sath) ----------
def api_signup(request):
    if request.method != 'POST': return JsonResponse({'error':'POST only'}, status=405)
    d = body(request); username, password = d.get('username','').strip(), d.get('password','')
    if len(username) < 3 or len(password) < 8:
        return JsonResponse({'error':'Username 3+ aur password 8+ characters'}, status=400)
    if User.objects.filter(username=username).exists():
        return JsonResponse({'error':'Ye username pehle se hai'}, status=400)
    user = User.objects.create_user(username=username, password=password, email=d.get('email',''))
    login(request, user)
    return JsonResponse({'id':user.id,'username':user.username,'role':'owner' if user.stores.exists() else 'customer'}, status=201)

def api_login(request):
    if request.method != 'POST': return JsonResponse({'error':'POST only'}, status=405)
    d = body(request); key = f"login:{request.META.get('REMOTE_ADDR')}:{d.get('username','')}"
    tries = cache.get(key, 0)
    if tries >= 5: return JsonResponse({'error':'Bohat zyada koshishein, 5 minute baad try karein'}, status=429)
    user = authenticate(request, username=d.get('username',''), password=d.get('password',''))
    if not user:
        cache.set(key, tries+1, 300)
        return JsonResponse({'error':'Username ya password ghalat'}, status=401)
    cache.delete(key); login(request, user)
    return JsonResponse({'id':user.id,'username':user.username,'is_superuser':user.is_superuser,
                         'role':'owner' if user.stores.exists() else 'customer'})

def api_logout(request):
    logout(request); return JsonResponse({'ok': True})

def api_me(request):
    u = request.user
    if not u.is_authenticated: return JsonResponse({'authenticated': False})
    return JsonResponse({'authenticated':True,'id':u.id,'username':u.username,
                         'role':'owner' if u.stores.exists() else 'customer','is_superuser':u.is_superuser})

def dashboard(request):
    """Totals hamesha database se ginay jate hain — report aur data kabhi alag nahi hote."""
    if not request.user.is_authenticated: return JsonResponse({'error':'Login required'}, status=401)
    stores = m.Store.objects.filter(owner=request.user)
    data = {
      'stores': stores.count(),
      'products': m.Product.objects.filter(store__in=stores).count(),
      'collections': m.Collection.objects.filter(store__in=stores).count(),
      'variants': m.Variant.objects.filter(product__store__in=stores).count(),
      'stock_value': str(sum((v.price*v.stock for v in m.Variant.objects.filter(product__store__in=stores)), start=0)),
      'carts': m.Cart.objects.filter(store__in=stores).count(),
      'reviews': m.Review.objects.filter(product__store__in=stores).count(),
      'avg_rating': m.Review.objects.filter(product__store__in=stores).aggregate(a=Avg('rating'))['a'],
      'unread_messages': m.ContactMessage.objects.filter(store__in=stores, is_read=False).count(),
      'pages': m.Page.objects.filter(store__in=stores).count(),
      'blog_posts': m.BlogPost.objects.filter(store__in=stores).count(),
    }
    return JsonResponse(data)

ALLOWED_IMG = {'.jpg','.jpeg','.png','.webp','.gif'}
def upload_product_image(request, pk):
    if request.method != 'POST': return JsonResponse({'error':'POST only'}, status=405)
    product = get_object_or_404(m.Product, pk=pk)
    if not can_write(request, product, MODULES['products'], 'products'):
        return JsonResponse({'error':'Permission denied'}, status=403)
    f = request.FILES.get('image')
    if not f: return JsonResponse({'error':'image file chahiye'}, status=400)
    if os.path.splitext(f.name)[1].lower() not in ALLOWED_IMG:
        return JsonResponse({'error':'Sirf jpg/png/webp/gif'}, status=400)
    if f.size > 3*1024*1024: return JsonResponse({'error':'File 3MB se bari hai'}, status=400)
    product.image = f; product.save()
    return JsonResponse({'image': product.image.url})

@ensure_csrf_cookie
def home(request): return render(request, 'index.html')
