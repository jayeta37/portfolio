from concurrent.futures import thread
from email import message
from math import e
import threading
from flask import Flask, redirect, render_template, request, url_for
from flask_mail import Mail, Message
from werkzeug.middleware.proxy_fix import ProxyFix
from dotenv import load_dotenv
import os
from datetime import date
import yaml

load_dotenv()

app = Flask(__name__)
# Behind Vercel's proxy: use the forwarded https scheme/host for absolute URLs (hreflang links)
app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1, x_host=1)

app.config['MAIL_SERVER'] = os.getenv('MAIL_SERVER')
app.config['MAIL_PORT'] = os.getenv('MAIL_PORT')
app.config['MAIL_USERNAME'] = os.getenv('MAIL_USERNAME')
app.config['MAIL_PASSWORD'] = os.getenv('MAIL_PASSWORD')
app.config['MAIL_USE_TLS'] = True
app.config['MAIL_USE_SSL'] = False

mail = Mail(app=app)

def send_email_async(message):
    with app.app_context():
        try:
            mail.send(message)
            print("Email sent")
        except Exception as e:
            print(f"Email not sent: {e}")

def load_yaml(path="static/data/info.yaml"):
    with open(path, 'r', encoding='utf-8') as stream:
        try:
            return yaml.safe_load(stream)
        except yaml.YAMLError as exc:
            print(exc)

def load_content(lang):
    """English content, with the German file laid over it for /de.

    A top-level key missing from info.de.yaml falls back to English; dicts
    (ui, personal_info) fall back field by field, lists are replaced whole.
    """
    data = load_yaml()
    if lang == 'de':
        for key, value in (load_yaml("static/data/info.de.yaml") or {}).items():
            if isinstance(value, dict) and isinstance(data.get(key), dict):
                data[key] = {**data[key], **value}
            else:
                data[key] = value
    return data

def render_home(lang):
    dob = date(1996, 3, 15)
    age = int((date.today() - dob).days / 365.2425)
    resume_data = load_content(lang)

    # Local portfolio files (e.g. a poster not yet added) are shown as a placeholder until they exist.
    # Local paths are made absolute so they also resolve under /de.
    for item in resume_data.get('portfolio', []):
        for key in ('thumbnail', 'link'):
            path = item.get(key) or ''
            local = bool(path) and not path.startswith('http')
            item[key + '_missing'] = local and not os.path.exists(path.lstrip('/'))
            if local and not path.startswith('/'):
                item[key] = '/' + path

    success = request.args.get('success')
    error = request.args.get('error')
    return render_template("index.html", data=resume_data, t=resume_data['ui'], lang=lang,
                           age=age, success=success, error=error)

@app.route("/")
def home():
    return render_home('en')

@app.route("/de")
def home_de():
    return render_home('de')

@app.route("/de/")
def home_de_slash():
    return redirect(url_for('home_de'), code=301)

@app.route("/send-mail", methods=['POST'])
def send_mail():
    name = request.form.get('name')
    email = request.form.get('email')
    subject = request.form.get('subject')
    message = request.form.get('message')

    msg = Message(
        subject=subject, 
        sender=app.config['MAIL_USERNAME'], 
        recipients=['jay37tawade@gmail.com']
        )
    msg.body = f"{name} ({email})\nPosted:\n\n{message}"

    try:
        thread = threading.Thread(target=send_email_async, args=(msg,))
        thread.start()
        # mail.send(msg)
        return redirect(url_for('home', success=True))
        # return render_template("index.html", success=True, error=None)
    except Exception as e:
        return redirect(url_for("home", error=str(e)))

if __name__ == "__main__":
    app.run(debug=True)