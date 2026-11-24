import datetime
import pathlib
import sqlite3

pathlib.Path("backups").mkdir(exist_ok=True)
name = datetime.datetime.now().strftime("backups/db_%Y%m%d_%H%M%S.sqlite3")

source = sqlite3.connect("db.sqlite3")
target = sqlite3.connect(name)
source.backup(target)
target.close()
source.close()

print("Saved", name)
