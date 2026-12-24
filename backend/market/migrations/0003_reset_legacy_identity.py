from django.db import migrations

def forward(apps,schema_editor):
    apps.get_model("authtoken","Token").objects.all().delete()
    apps.get_model("market","Profile").objects.update(phone_verified=False)
    # Legacy approvals have no review evidence; require fresh review. Fictional seed can be reapplied.
    apps.get_model("market","Provider").objects.update(approved=False,available=False)

class Migration(migrations.Migration):
    dependencies=[("market","0002_otpgate_profile_consent_at_alter_profile_role_and_more"),("authtoken","0004_alter_tokenproxy_options")]
    operations=[migrations.RunPython(forward,migrations.RunPython.noop)]
