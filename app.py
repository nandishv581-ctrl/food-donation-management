import os
import mysql.connector
from dotenv import load_dotenv
from flask import Flask, request, jsonify, render_template, redirect, session
from werkzeug.security import generate_password_hash, check_password_hash

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY")

# Database connection
db = mysql.connector.connect(
    host=os.getenv("DB_HOST"),
    user=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD"),
    database=os.getenv("DB_NAME")
)

cursor = db.cursor(dictionary=True)

cursor = db.cursor(dictionary=True)


# ---------------- HOME PAGE ----------------

@app.route('/')
def home():
    return render_template('index.html')


# ---------------- REGISTER ----------------

@app.route('/register', methods=['GET', 'POST'])
def register():

    if request.method == 'GET':
        return render_template('register.html')

    name = request.form['name']
    email = request.form['email']
    password = generate_password_hash(request.form['password'])
    role = request.form['role']

    try:
        cursor.execute(
            """
            INSERT INTO users (name, email, password, role)
            VALUES (%s, %s, %s, %s)
            """,
            (name, email, password, role)
        )

        db.commit()

        return """
        <h2>Registration successful!</h2>
        <a href="/login">Click here to Login</a>
        """

    except mysql.connector.IntegrityError:
        db.rollback()
        return "Email already exists. Please use another email."


# ---------------- LOGIN ----------------

@app.route('/login', methods=['GET', 'POST'])
def login():

    if request.method == 'GET':
        return render_template('login.html')

    email = request.form['email']
    password = request.form['password']
    role = request.form['role']

    cursor.execute(
        "SELECT * FROM users WHERE email=%s AND role=%s",
        (email, role)
    )

    user = cursor.fetchone()

    if user and check_password_hash(user['password'], password):

        session['user_id'] = user['id']
        session['name'] = user['name']
        session['role'] = user['role']

        if user['role'] == 'Donor':
            return redirect('/donor_dashboard')

        elif user['role'] == 'NGO':
            return redirect('/ngo_dashboard')

    return "Invalid email, password or role."


# ---------------- DONOR DASHBOARD ----------------

@app.route('/donor_dashboard')
def donor_dashboard():

    if 'user_id' not in session or session.get('role') != 'Donor':
        return redirect('/login')

    return render_template('donor_dashboard.html')


# ---------------- NGO DASHBOARD ----------------

@app.route('/ngo_dashboard')
def ngo_dashboard():

    if 'user_id' not in session or session.get('role') != 'NGO':
        return redirect('/login')

    return render_template('ngo_dashboard.html')


# ---------------- DONATE FOOD ----------------

@app.route('/donate', methods=['POST'])
def donate():

    if 'user_id' not in session or session.get('role') != 'Donor':
        return jsonify({"error": "Please login as a donor"}), 401

    data = request.get_json(silent=True) or request.form

    try:
        cursor.execute(
            """
            INSERT INTO donations
            (donor_id, food_name, quantity, food_type, location, expiry_date)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (
                session['user_id'],
                data['food_name'],
                data['quantity'],
                data['food_type'],
                data['location'],
                data['expiry_date']
            )
        )

        db.commit()

        return jsonify({
            "message": "Food donation added successfully!"
        })

    except Exception as e:
        db.rollback()
        return jsonify({"error": str(e)}), 400


# ---------------- VIEW AVAILABLE DONATIONS ----------------

@app.route('/donations')
def view_donations():

    if 'user_id' not in session:
        return redirect('/login')

    cursor.execute(
        "SELECT * FROM donations WHERE status='Available'"
    )

    donations = cursor.fetchall()

    return jsonify(donations)


# ---------------- REQUEST FOOD ----------------

@app.route('/request_food', methods=['POST'])
def request_food():

    if 'user_id' not in session or session.get('role') != 'NGO':
        return jsonify({"error": "Please login as an NGO"}), 401

    data = request.get_json(silent=True) or request.form

    try:
        donation_id = data['donation_id']
        ngo_id = session['user_id']

        cursor.execute(
            "SELECT id FROM donations WHERE id=%s AND status='Available'",
            (donation_id,)
        )

        donation = cursor.fetchone()

        if not donation:
            return jsonify({"error": "Donation is not available"}), 404

        cursor.execute(
            """
            INSERT INTO requests (donation_id, ngo_id)
            VALUES (%s, %s)
            """,
            (donation_id, ngo_id)
        )

        db.commit()

        return jsonify({
            "message": "Food requested successfully!"
        })

    except Exception as e:
        db.rollback()
        return jsonify({"error": str(e)}), 400


# ---------------- VIEW REQUESTS ----------------

@app.route('/requests')
def view_requests():

    if 'user_id' not in session:
        return redirect('/login')

    cursor.execute(
        """
        SELECT requests.id,
               donations.food_name,
               users.name AS ngo_name,
               requests.request_status
        FROM requests
        JOIN donations
        ON requests.donation_id = donations.id
        JOIN users
        ON requests.ngo_id = users.id
        """
    )

    result = cursor.fetchall()

    return jsonify(result)
# ---------------- DONOR VIEW REQUESTS ----------------

@app.route('/donor_requests')
def donor_requests():

    if 'user_id' not in session or session.get('role') != 'Donor':
        return redirect('/login')

    cursor.execute("""
        SELECT requests.id,
               donations.food_name,
               donations.quantity,
               users.name AS ngo_name,
               requests.request_status
        FROM requests
        JOIN donations
        ON requests.donation_id = donations.id
        JOIN users
        ON requests.ngo_id = users.id
        WHERE donations.donor_id = %s
        ORDER BY requests.id DESC
    """, (session['user_id'],))

    all_requests = cursor.fetchall()

    return render_template(
        'donor_requests.html',
        requests=all_requests
    )


# ---------------- ACCEPT OR REJECT REQUEST ----------------

@app.route('/update_request/<int:request_id>', methods=['POST'])
def update_request(request_id):

    if 'user_id' not in session or session.get('role') != 'Donor':
        return jsonify({"error": "Unauthorized"}), 401

    action = request.json.get('action')

    if action not in ['Accepted', 'Rejected']:
        return jsonify({"error": "Invalid action"}), 400

    cursor.execute("""
        SELECT requests.id, requests.request_status,
               donations.id AS donation_id
        FROM requests
        JOIN donations
        ON requests.donation_id = donations.id
        WHERE requests.id = %s
        AND donations.donor_id = %s
    """, (request_id, session['user_id']))

    result = cursor.fetchone()

    if not result:
        return jsonify({"error": "Request not found"}), 404

    if result['request_status'] != 'Pending':
        return jsonify({"error": "Request already processed"}), 400

    try:
        cursor.execute("""
            UPDATE requests
            SET request_status = %s
            WHERE id = %s
        """, (action, request_id))

        if action == 'Accepted':

            cursor.execute("""
                UPDATE donations
                SET status = 'Reserved'
                WHERE id = %s
            """, (result['donation_id'],))

            cursor.execute("""
                UPDATE requests
                SET request_status = 'Rejected'
                WHERE donation_id = %s
                AND id != %s
                AND request_status = 'Pending'
            """, (result['donation_id'], request_id))

        db.commit()

        return jsonify({
            "message": "Request " + action.lower() + " successfully!"
        })

    except Exception as e:
        db.rollback()
        return jsonify({"error": str(e)}), 500
# ---------------- DONOR MARKS FOOD HANDED OVER ----------------

@app.route('/mark_handed_over/<int:request_id>', methods=['POST'])
def mark_handed_over(request_id):

    if 'user_id' not in session or session.get('role') != 'Donor':
        return jsonify({"error": "Unauthorized"}), 401

    cursor.execute("""
        SELECT requests.id
        FROM requests
        JOIN donations ON requests.donation_id = donations.id
        WHERE requests.id = %s
        AND donations.donor_id = %s
        AND requests.request_status = 'Accepted'
    """, (request_id, session['user_id']))

    result = cursor.fetchone()

    if not result:
        return jsonify({"error": "Request not found or not accepted"}), 404

    cursor.execute("""
        UPDATE requests
        SET request_status = 'Handed Over'
        WHERE id = %s
    """, (request_id,))

    db.commit()

    return jsonify({"message": "Food marked as handed over!"})


# ---------------- NGO CONFIRMS FOOD RECEIVED ----------------

@app.route('/confirm_received/<int:request_id>', methods=['POST'])
def confirm_received(request_id):

    if 'user_id' not in session or session.get('role') != 'NGO':
        return jsonify({"error": "Unauthorized"}), 401

    cursor.execute("""
        SELECT id
        FROM requests
        WHERE id = %s
        AND ngo_id = %s
        AND request_status = 'Handed Over'
    """, (request_id, session['user_id']))

    result = cursor.fetchone()

    if not result:
        return jsonify({"error": "Request not found or not handed over"}), 404

    cursor.execute("""
        UPDATE requests
        SET request_status = 'Completed'
        WHERE id = %s
    """, (request_id,))

    cursor.execute("""
        UPDATE donations
        SET status = 'Completed'
        WHERE id = (
            SELECT donation_id FROM requests WHERE id = %s
        )
    """, (request_id,))

    db.commit()

    return jsonify({"message": "Food received successfully!"})


# ---------------- NGO VIEW REQUEST HISTORY ----------------

@app.route('/ngo_requests')
def ngo_requests():

    if 'user_id' not in session or session.get('role') != 'NGO':
        return redirect('/login')

    cursor.execute("""
        SELECT requests.id,
               donations.food_name,
               donations.quantity,
               requests.request_status
        FROM requests
        JOIN donations ON requests.donation_id = donations.id
        WHERE requests.ngo_id = %s
        ORDER BY requests.id DESC
    """, (session['user_id'],))

    all_requests = cursor.fetchall()

    return render_template(
        'ngo_requests.html',
        requests=all_requests
    )


# ---------------- LOGOUT ----------------

@app.route('/logout')
def logout():

    session.clear()

    return redirect('/')


# ---------------- RUN APPLICATION ----------------

if __name__ == '__main__':
    app.run(debug=True)