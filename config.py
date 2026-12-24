import os

from flask.cli import load_dotenv

load_dotenv()

DB_CONNECTION = os.environ["DB_CONNECTION"]
SECRET_KEY = os.environ["SECRET_KEY"]