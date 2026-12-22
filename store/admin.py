from django.contrib import admin
from . import models as m
for model in [m.Store,m.Collection,m.Product,m.Variant,m.Cart,m.CartItem,m.Section,m.Block,
              m.Menu,m.MenuItem,m.ThemeSetting,m.Page,m.BlogPost,m.Review,m.ContactMessage]:
    admin.site.register(model)
