from flask import Flask, render_template, request, redirect, session
import sqlite3
import random
import string
import qrcode
import io
import requests
import base64

from datetime import datetime, timedelta

app = Flask(__name__)
app.secret_key = "secretkey"


# =========================
# DATABASE CONNECTION
# =========================
def connect_db():

    conn = sqlite3.connect('database.db')
    conn.row_factory = sqlite3.Row

    return conn


# =========================
# CREATE TABLE
# =========================
def create_table():

    conn = connect_db()

    conn.execute('''
        CREATE TABLE IF NOT EXISTS vouchers (

            id INTEGER PRIMARY KEY AUTOINCREMENT,
            code TEXT,
            duration TEXT,
            status TEXT,
            expires_at TEXT

        )
    ''')

    conn.commit()
    conn.close()


create_table()


# =========================
# QR GENERATOR
# =========================
def generate_qr(code, duration):

    data = f"WiFi Voucher: {code} | Duration: {duration}"

    qr = qrcode.make(data)

    buffer = io.BytesIO()

    qr.save(buffer, format="PNG")

    img_str = base64.b64encode(
        buffer.getvalue()
    ).decode()

    return img_str


# =========================
# SEND SMS FUNCTION
# =========================
def send_sms(phone, message):

    # YOUR BEEM API DETAILS
    api_key = "a25969878dac5b33"
    secret_key = "Mzl1MzcyZDc3NTgOMDIWNTgyOGLJzNzMyNDU1ZjkwMjUZODCONTM00ThiN2U4MTZK ZjlyMmZhMTFjMDJKMTFINg=="

    url = "https://apisms.beem.africa/v1/send"

    credentials = f"{api_key}:{secret_key}"

    encoded_credentials = base64.b64encode(
        credentials.encode()
    ).decode()

    headers = {
        "Authorization": f"Basic {encoded_credentials}",
        "Content-Type": "application/json"
    }

    payload = {

        "source_addr": "INFO",
        "schedule_time": "",
        "encoding": 0,
        "message": message,

        "recipients": [
            {
                "recipient_id": 1,
                "dest_addr": phone
            }
        ]
    }

    response = requests.post(
        url,
        json=payload,
        headers=headers
    )

    print(response.text)

    return response.text


# =========================
# LOGIN PAGE
# =========================
@app.route('/', methods=['GET', 'POST'])
def login():

    if request.method == 'POST':

        username = request.form['username']
        password = request.form['password']

        if username == "admin" and password == "1234":

            session['admin'] = username

            return redirect('/dashboard')

    return render_template('login.html')


# =========================
# DASHBOARD
# =========================
@app.route('/dashboard')
def dashboard():

    if 'admin' not in session:
        return redirect('/')

    return render_template('dashboard.html')


# =========================
# GENERATE VOUCHER
# =========================
@app.route('/generate', methods=['POST'])
def generate():

    if 'admin' not in session:
        return redirect('/')

    duration = request.form['duration']

    code = ''.join(
        random.choices(
            string.ascii_uppercase + string.digits,
            k=8
        )
    )

    now = datetime.now()

    # EXPIRY TIME
    if duration == "1 Hour":

        expiry = now + timedelta(hours=1)

    elif duration == "5 Hours":

        expiry = now + timedelta(hours=5)

    elif duration == "24 Hours":

        expiry = now + timedelta(hours=24)

    else:

        expiry = now + timedelta(days=7)

    conn = connect_db()

    conn.execute("""

        INSERT INTO vouchers
        (code, duration, status, expires_at)

        VALUES (?, ?, ?, ?)

    """, (code, duration, "Unused", expiry))

    conn.commit()
    conn.close()

    return redirect('/vouchers')


# =========================
# VIEW VOUCHERS
# =========================
@app.route('/vouchers')
def vouchers():

    if 'admin' not in session:
        return redirect('/')

    conn = connect_db()

    rows = conn.execute(
        "SELECT * FROM vouchers"
    ).fetchall()

    conn.close()

    voucher_list = []

    now = datetime.now()

    for v in rows:

        status = "Expired"

        if (
            v["expires_at"]
            and datetime.fromisoformat(
                v["expires_at"]
            ) > now
        ):

            status = v["status"]

        qr = generate_qr(
            v["code"],
            v["duration"]
        )

        voucher_list.append({

            "id": v["id"],
            "code": v["code"],
            "duration": v["duration"],
            "status": status,
            "qr": qr

        })

    return render_template(
        'vouchers.html',
        vouchers=voucher_list
    )


# =========================
# DELETE VOUCHER
# =========================
@app.route('/delete/<int:id>')
def delete(id):

    if 'admin' not in session:
        return redirect('/')

    conn = connect_db()

    conn.execute(
        "DELETE FROM vouchers WHERE id=?",
        (id,)
    )

    conn.commit()
    conn.close()

    return redirect('/vouchers')


# =========================
# LOGOUT
# =========================
@app.route('/logout')
def logout():

    session.clear()

    return redirect('/')


# =========================
# HOTSPOT LOGIN PAGE
# =========================
@app.route('/hotspot')
def hotspot():

    return render_template(
        'hotspot_login.html'
    )


# =========================
# SIMULATED HOTSPOT LOGIN
# =========================
@app.route('/simulate_login', methods=['POST'])
def simulate_login():

    code = request.form['code']

    conn = connect_db()

    voucher = conn.execute(

        "SELECT * FROM vouchers WHERE code=?",

        (code,)

    ).fetchone()

    conn.close()

    if voucher:

        return """
        <h2 style='color:green;text-align:center'>

            Internet Access Granted ✅

        </h2>
        """

    return """
    <h2 style='color:red;text-align:center'>

        Invalid Voucher ❌

    </h2>
    """


# =========================
# PAYMENT PAGE
# =========================
@app.route('/payment')
def payment():

    return render_template(
        'payment.html'
    )


# =========================
# PROCESS PAYMENT
# =========================
@app.route('/process_payment', methods=['POST'])
def process_payment():

    phone = request.form['phone']
    duration = request.form['duration']

    # GENERATE CODE
    code = ''.join(

        random.choices(
            string.ascii_uppercase + string.digits,
            k=8
        )

    )

    now = datetime.now()

    # EXPIRY
    if duration == "1 Hour":

        expiry = now + timedelta(hours=1)

    elif duration == "5 Hours":

        expiry = now + timedelta(hours=5)

    elif duration == "24 Hours":

        expiry = now + timedelta(hours=24)

    else:

        expiry = now + timedelta(days=7)

    # SAVE TO DATABASE
    conn = connect_db()

    conn.execute("""

        INSERT INTO vouchers
        (code, duration, status, expires_at)

        VALUES (?, ?, ?, ?)

    """, (code, duration, "Unused", expiry))

    conn.commit()
    conn.close()

    # SMS MESSAGE
    sms_message = f"""
WiFi Voucher

Code: {code}
Duration: {duration}

Thank you for purchasing.
"""

    # SEND SMS
    send_sms(phone, sms_message)

    return f"""

    <h2 style='text-align:center;color:green'>

        Payment Successful ✅

    </h2>

    <h3 style='text-align:center'>

        Voucher sent to:

    </h3>

    <h2 style='text-align:center'>

        {phone}

    </h2>

    <h1 style='text-align:center'>

        Voucher: {code}

    </h1>

    """


# =========================
# RUN APP
# =========================
if __name__ == '__main__':

    app.run(debug=True)