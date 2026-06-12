from flask import Flask, request, jsonify
import mysql.connector

app = Flask(__name__)

# Replace with your actual database credentials and table name
DB_CONFIG = {
    'host': '127.0.0.1',
    'user': 'root',
    'password': 'Aa@123456',
    'database': 'wcsdata',
    'port': 3306  # Default MySQL port
}
TABLE_NAME = 'orderInformation' #table name in db
COLUMN_MAPPING = {
    'barcode': 'barcode',
    'order_no': 'order_number',
    'destination1': 'destination1',
    'destination2': 'destination2',
    'label_required': 'label_required',
    'storage_type': 'storage_type',
    'update_time': 'update_time'
    # Adjust the database column names on the right side if they are different
}

@app.route('/receive_data', methods=['POST'])
def receive_data():
    try:
        if not request.is_json:
            return jsonify({'error': 'Request body must be JSON'}), 400

        data = request.get_json()

        # Map the received JSON data to database columns
        db_data = {}
        for json_key, db_column in COLUMN_MAPPING.items():
            if json_key in data:
                db_data[db_column] = data[json_key]
            else:
                return jsonify({'error': f'Missing key in JSON: {json_key}'}), 400

        # Connect to the MySQL database
        mydb = mysql.connector.connect(**DB_CONFIG)
        cursor = mydb.cursor()

        # Construct the INSERT statement
        columns = ', '.join(db_data.keys())
        placeholders = ', '.join(['%s'] * len(db_data))
        sql = f"INSERT INTO {TABLE_NAME} ({columns}) VALUES ({placeholders})"
        values = tuple(db_data.values())

        # Execute the query
        cursor.execute(sql, values)
        mydb.commit()

        return jsonify({'message': 'Data added to database successfully', 'rows_affected': cursor.rowcount}), 201

    except mysql.connector.Error as err:
        return jsonify({'error': f'Database error: {err}'}), 500
    except Exception as e:
        return jsonify({'error': f'An error occurred: {e}'}), 500
    finally:
        if mydb and mydb.is_connected():
            cursor.close()
            mydb.close()

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0')