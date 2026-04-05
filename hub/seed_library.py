"""
SAKALA Hub — Library Seed Script
Seeds the library catalog with 50 books: Kreyol children's books, Haitian history,
practical skills, health guides, and fiction.

Usage: python seed_library.py
"""

from datetime import datetime
from models import get_db, init_db

BOOKS = [
    # --- Haitian Literature (Fiction / Poetry) ---
    ("Gouverneurs de la rosee", "Jacques Roumain", "978-2-7427-0591-1", "FR", "fiction"),
    ("Dezafi", "Franketienne", None, "KR", "fiction"),
    ("Mur a crever", "Franketienne", None, "FR", "fiction"),
    ("Ultravocal", "Franketienne", None, "FR", "fiction"),
    ("Breath, Eyes, Memory", "Edwidge Danticat", "978-1-56947-261-2", "EN", "fiction"),
    ("Krik? Krak!", "Edwidge Danticat", "978-1-56947-025-0", "EN", "fiction"),
    ("The Farming of Bones", "Edwidge Danticat", "978-1-56947-126-4", "EN", "fiction"),
    ("Claire of the Sea Light", "Edwidge Danticat", "978-0-307-27179-9", "EN", "fiction"),
    ("Amour, colere et folie", "Marie Vieux-Chauvet", "978-2-07-040768-3", "FR", "fiction"),
    ("La fille du Ciel", "Marie Vieux-Chauvet", None, "FR", "fiction"),
    ("Compere General Soleil", "Jacques Stephen Alexis", None, "FR", "fiction"),
    ("Les arbres musiciens", "Jacques Stephen Alexis", None, "FR", "fiction"),
    ("Le crayon du bon Dieu n'a pas de gomme", "Louis-Philippe Dalembert", None, "FR", "fiction"),
    ("Pays sans chapeau", "Dany Laferriere", "978-2-89052-814-3", "FR", "fiction"),
    ("L'enigme du retour", "Dany Laferriere", "978-2-246-75231-9", "FR", "fiction"),

    # --- Kreyol Children's Books ---
    ("Ti Jak ak Pyebwa Majik", "Jocelyne Trouillot", None, "KR", "children"),
    ("Grann Mango", "Jocelyne Trouillot", None, "KR", "children"),
    ("Tezen", "Jocelyne Trouillot", None, "KR", "children"),
    ("Kaselezo", "Josaphat-Robert Large", None, "KR", "children"),
    ("Jan Danto", "Ezili Danto", None, "KR", "children"),
    ("Bef ak Kabrit", "Maud Robart", None, "KR", "children"),
    ("Timoun Lekol", "Jean-Robert Placide", None, "KR", "children"),
    ("Pwezi pou Timoun", "Georges Castera", None, "KR", "poetry"),

    # --- Haitian History ---
    ("The Black Jacobins", "C.L.R. James", "978-0-679-72467-4", "EN", "history"),
    ("Silencing the Past", "Michel-Rolph Trouillot", "978-0-8070-4311-8", "EN", "history"),
    ("Haiti: The Aftershocks of History", "Laurent Dubois", "978-0-8050-9335-4", "EN", "history"),
    ("Avengers of the New World", "Laurent Dubois", "978-0-674-01826-0", "EN", "history"),
    ("Written in Blood: The Story of the Haitian People", "Robert Debs Heinl", "978-0-7618-3578-7", "EN", "history"),
    ("Baron de Vastey and the Origins of Black Atlantic Humanism", "Marlene Daut", "978-1-137-53123-9", "EN", "history"),
    ("Tropics of Haiti", "Marlene Daut", "978-1-78660-544-7", "EN", "history"),
    ("Haiti Fights Back", "Jemima Pierre", "978-1-108-83725-6", "EN", "history"),
    ("Istwa Dayiti", "Michel-Rolph Trouillot", None, "KR", "history"),
    ("Toussaint Louverture", "Philippe Girard", "978-0-465-09412-0", "EN", "history"),

    # --- Health & Wellness ---
    ("Ou Malad? Gid Sante pou Fanmi", "Partners in Health", None, "KR", "health"),
    ("Kolera: Sa Ou Dwe Konnen", "MSPP/WHO", None, "KR", "health"),
    ("Swen Timoun: Gid pou Manman", "UNICEF Haiti", None, "KR", "health"),
    ("Nitrisyon pou Timoun", "UNICEF Haiti", None, "KR", "health"),
    ("Where There Is No Doctor", "David Werner", "978-0-942364-15-6", "EN", "health"),
    ("Where There Is No Dentist", "Murray Dickson", "978-0-942364-05-7", "EN", "health"),
    ("Premye Swen: Gid Premye Sekou", "Red Cross Haiti", None, "KR", "health"),

    # --- Practical Skills ---
    ("Agrikilti Dirab pou Ayiti", "MARNDR", None, "KR", "skills"),
    ("Elevaj Poul: Gid Pratik", "FAO Haiti", None, "KR", "skills"),
    ("Kouman Pou Fe Dlo Pwop", "DINEPA", None, "KR", "skills"),
    ("Konstriksyon Kay Rezistan", "UN-Habitat Haiti", None, "KR", "skills"),
    ("Reparasyon Motosiklet", "Jean-Claude Martineau", None, "KR", "skills"),
    ("Koud ak Kreyasyon: Gid Koutirye", "Atelier Fanm Vanyan", None, "KR", "skills"),
    ("Biznis Ti Machann: Kijan Pou Kalkile Pwofi", "Fonkoze", None, "KR", "skills"),

    # --- Reference ---
    ("Diksyone Kreyol Vilsen", "Freeman Vilsen", None, "KR", "reference"),
    ("Gramme Kreyol Ayisyen", "Albert Valdman", "978-0-253-34576-7", "KR", "reference"),
    ("Konstitisyon Repiblik Dayiti 1987", "Repiblik Dayiti", None, "KR", "reference"),
]


def seed():
    """Insert all sample books into the database."""
    init_db()
    db = get_db()
    now = datetime.now().isoformat()

    # Check if already seeded
    count = db.execute("SELECT COUNT(*) FROM books").fetchone()[0]
    if count > 0:
        print(f"[INFO] Library already has {count} books. Skipping seed.")
        print("[INFO] To re-seed, delete sakala.db and run again.")
        db.close()
        return

    for title, author, isbn, lang, category in BOOKS:
        db.execute("""
            INSERT INTO books (title, author, isbn, language, category, status, added_date)
            VALUES (?, ?, ?, ?, ?, 'available', ?)
        """, (title, author, isbn, lang, category, now))

    db.commit()
    db.close()
    print(f"[SAKALA] Seeded {len(BOOKS)} books into the library.")
    print("[SAKALA] Categories: fiction, children, history, health, skills, reference, poetry")


if __name__ == "__main__":
    seed()
