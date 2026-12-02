"""Point d'entrée : python run.py (ou flask run avec FLASK_APP=app.app)."""
from app.app import app

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
