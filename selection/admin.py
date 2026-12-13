from django.contrib import admin
from .models import Car,Consultation
@admin.register(Car)
class CarAdmin(admin.ModelAdmin):
    list_display=['name','body','generation','new_price','used_price','catalog_state','is_demo','active']
    list_filter=['body','is_demo','active','transmission']
    search_fields=['name','generation','source']
@admin.register(Consultation)
class ConsultationAdmin(admin.ModelAdmin):
    list_display=['id','created_at','knowledge_version']
    readonly_fields=['id','session_key','answers','result','knowledge_version','created_at']
    def has_add_permission(self,request): return False
