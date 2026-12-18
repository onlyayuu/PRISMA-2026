import os
from dotenv import load_dotenv
from flask import Flask
from models import db

load_dotenv()

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv('DATABASE_URL')
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY')
db.init_app(app)

with app.app_context():
    db.create_all()

@app.route('/')
def index():
    return "DATABASE SIAP"

if __name__ == '__main__':
    app.run(debug=True)