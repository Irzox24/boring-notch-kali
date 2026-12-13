"""Render Settings with GTK fixtures and check its footer against CLI metadata."""
import json, os, subprocess
from pathlib import Path
import notch
fixture = Path(__file__).with_name("test_ui_system.py").read_text()
exec(fixture.split("# Send actual synthesized")[0])
app.tab = "settings"
version = json.loads(Path(notch.__file__).with_name("version.json").read_text())["display_version"]
assert subprocess.check_output(["bash","run.sh","--version"],text=True).strip() == "Boring Notch Linux "+version
drawn=[]
original=notch.text
def observe(*args,**kwargs):
    drawn.append(args[3])
    return original(*args,**kwargs)
notch.text=observe
def finish(_):
    if os.getenv("BN_SETTINGS_PREVIEW"):
        subprocess.run(["import","-window","Boring Notch Linux - Standalone",os.environ["BN_SETTINGS_PREVIEW"]],check=False)
    notch.gtk.gtk_widget_destroy(app.w)
    return 0
cb=C.CFUNCTYPE(notch.I,notch.P)(finish)
notch.gl.g_timeout_add(950,C.cast(cb,notch.P),None)
notch.gtk.gtk_main()
assert not app.failed and version+" | Local preferences" in drawn
print("PASS: Settings footer and CLI",version)
