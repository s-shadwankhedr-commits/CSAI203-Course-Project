"""Repository layer (Bonus 1C): the only code that talks to the database.

Controllers and services call these classes; they never touch db.session or
Model.query themselves. Swapping SQLite for another store means changing this
package only.
"""
