from flask import Flask, render_template, request, redirect, url_for, flash
import sqlite3
from datetime import date

app = Flask(__name__)
app.secret_key = 'attendance_secret_key'
DATABASE = 'attendance.db'


def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            roll_number TEXT NOT NULL UNIQUE,
            class_name TEXT NOT NULL,
            email TEXT
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS attendance (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            date TEXT NOT NULL,
            status TEXT NOT NULL CHECK(status IN ('Present', 'Absent')),
            FOREIGN KEY (student_id) REFERENCES students(id),
            UNIQUE(student_id, date)
        )
    ''')
    conn.commit()
    conn.close()


# ─── HOME / LIST STUDENTS ─────────────────────────────────────────────────────
@app.route('/')
def index():
    conn = get_db()
    students = conn.execute('SELECT * FROM students ORDER BY name').fetchall()
    conn.close()
    return render_template('index.html', students=students)


# ─── ADD STUDENT ──────────────────────────────────────────────────────────────
@app.route('/add', methods=['GET', 'POST'])
def add_student():
    if request.method == 'POST':
        name = request.form['name'].strip()
        roll_number = request.form['roll_number'].strip()
        class_name = request.form['class_name'].strip()
        email = request.form['email'].strip()

        if not name or not roll_number or not class_name:
            flash('Name, Roll Number, and Class are required!', 'danger')
            return redirect(url_for('add_student'))

        try:
            conn = get_db()
            conn.execute(
                'INSERT INTO students (name, roll_number, class_name, email) VALUES (?, ?, ?, ?)',
                (name, roll_number, class_name, email)
            )
            conn.commit()
            conn.close()
            flash('Student added successfully!', 'success')
            return redirect(url_for('index'))
        except sqlite3.IntegrityError:
            flash('Roll number already exists!', 'danger')
            return redirect(url_for('add_student'))

    return render_template('add_student.html', student=None)


# ─── EDIT STUDENT ─────────────────────────────────────────────────────────────
@app.route('/edit/<int:student_id>', methods=['GET', 'POST'])
def edit_student(student_id):
    conn = get_db()
    student = conn.execute('SELECT * FROM students WHERE id = ?', (student_id,)).fetchone()
    conn.close()

    if not student:
        flash('Student not found!', 'danger')
        return redirect(url_for('index'))

    if request.method == 'POST':
        name = request.form['name'].strip()
        roll_number = request.form['roll_number'].strip()
        class_name = request.form['class_name'].strip()
        email = request.form['email'].strip()

        if not name or not roll_number or not class_name:
            flash('Name, Roll Number, and Class are required!', 'danger')
            return redirect(url_for('edit_student', student_id=student_id))

        try:
            conn = get_db()
            conn.execute(
                'UPDATE students SET name=?, roll_number=?, class_name=?, email=? WHERE id=?',
                (name, roll_number, class_name, email, student_id)
            )
            conn.commit()
            conn.close()
            flash('Student updated successfully!', 'success')
            return redirect(url_for('index'))
        except sqlite3.IntegrityError:
            flash('Roll number already exists!', 'danger')
            return redirect(url_for('edit_student', student_id=student_id))

    return render_template('add_student.html', student=student)


# ─── DELETE STUDENT ───────────────────────────────────────────────────────────
@app.route('/delete/<int:student_id>', methods=['POST'])
def delete_student(student_id):
    conn = get_db()
    conn.execute('DELETE FROM attendance WHERE student_id = ?', (student_id,))
    conn.execute('DELETE FROM students WHERE id = ?', (student_id,))
    conn.commit()
    conn.close()
    flash('Student deleted successfully!', 'success')
    return redirect(url_for('index'))


# ─── MARK ATTENDANCE ──────────────────────────────────────────────────────────
@app.route('/attendance', methods=['GET', 'POST'])
def mark_attendance():
    conn = get_db()
    students = conn.execute('SELECT * FROM students ORDER BY name').fetchall()

    today = date.today().isoformat()
    selected_date = request.args.get('date', today)

    # Existing attendance for selected date
    existing = {row['student_id']: row['status'] for row in
                conn.execute('SELECT student_id, status FROM attendance WHERE date = ?', (selected_date,)).fetchall()}

    if request.method == 'POST':
        selected_date = request.form.get('date', today)
        for student in students:
            status = request.form.get(f'status_{student["id"]}', 'Absent')
            conn.execute('''
                INSERT INTO attendance (student_id, date, status) VALUES (?, ?, ?)
                ON CONFLICT(student_id, date) DO UPDATE SET status=excluded.status
            ''', (student['id'], selected_date, status))
        conn.commit()
        conn.close()
        flash(f'Attendance for {selected_date} saved successfully!', 'success')
        return redirect(url_for('mark_attendance', date=selected_date))

    conn.close()
    return render_template('attendance.html', students=students,
                           selected_date=selected_date, existing=existing)


# ─── VIEW ATTENDANCE ──────────────────────────────────────────────────────────
@app.route('/view_attendance')
def view_attendance():
    conn = get_db()
    student_filter = request.args.get('student_id', '')
    date_filter = request.args.get('date', '')

    query = '''
        SELECT a.id, s.name, s.roll_number, s.class_name, a.date, a.status
        FROM attendance a JOIN students s ON a.student_id = s.id
        WHERE 1=1
    '''
    params = []
    if student_filter:
        query += ' AND a.student_id = ?'
        params.append(student_filter)
    if date_filter:
        query += ' AND a.date = ?'
        params.append(date_filter)
    query += ' ORDER BY a.date DESC, s.name'

    records = conn.execute(query, params).fetchall()
    students = conn.execute('SELECT * FROM students ORDER BY name').fetchall()
    conn.close()
    return render_template('view_attendance.html', records=records,
                           students=students, student_filter=student_filter,
                           date_filter=date_filter)


if __name__ == '__main__':
    init_db()
    app.run(debug=True)
