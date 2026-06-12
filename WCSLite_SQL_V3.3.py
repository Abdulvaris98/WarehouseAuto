import socket
import struct
import time
import datetime
import tkinter as tk
from tkinter import ttk, scrolledtext
import mysql.connector  # Import the MySQL connector

class GUI:
    def __init__(self, master):
        self.master = master
        self.master.title("WCS Server Lite V3.3")

        # Create a frame for the status
        self.frame_status = ttk.LabelFrame(self.master, text="Status")
        self.frame_status.grid(column=0, row=0, padx=10, pady=10, sticky="nsew")
        self.frame_status.columnconfigure(0, weight=1) # Allow status to expand
        self.frame_status.columnconfigure(1, weight=1) # Allow db status to expand

        # Status label (PLC connection)
        self.status_text = tk.StringVar()
        self.status_label = ttk.Label(self.frame_status, textvariable=self.status_text)
        self.status_label.grid(column=0, row=0, padx=10, pady=10, sticky="ew")

        # Database Status label
        self.db_status_text = tk.StringVar()
        self.db_status_label = ttk.Label(self.frame_status, textvariable=self.db_status_text)
        self.db_status_label.grid(column=2, row=0, padx=10, pady=10, sticky="ew")
        self.update_db_status("Not Connected")

        # Create a canvas for the blinking circle (PLC connection)
        self.canvas = tk.Canvas(self.frame_status, width=20, height=20)
        self.canvas.grid(column=1, row=0, padx=10, pady=10)
        self.blinking_circle = self.canvas.create_oval(2, 2, 18, 18, fill="yellow")

        # Create a frame for the received messages
        self.frame_received = ttk.LabelFrame(self.master, text="Received Messages")
        self.frame_received.grid(column=0, row=1, padx=10, pady=10, sticky="nsew")

        self.received_text = scrolledtext.ScrolledText(self.frame_received, wrap=tk.WORD, width=90, height=50)
        self.received_text.grid(column=0, row=0, padx=10, pady=10)

        # Create a frame for the sent messages
        self.frame_sent = ttk.LabelFrame(self.master, text="Sent Messages")
        self.frame_sent.grid(column=1, row=1, padx=10, pady=10, sticky="nsew")

        self.sent_text = scrolledtext.ScrolledText(self.frame_sent, wrap=tk.WORD, width=90, height=50)
        self.sent_text.grid(column=0, row=0, padx=10, pady=10)

        # Create a Clear button
        self.clear_button = ttk.Button(self.master, text="Clear Messages", command=self.clear_messages)
        self.clear_button.grid(column=0, row=2, padx=10, pady=10)

        self.is_connected = False
        self.blinking_state = False
        self.blink_circle()

    def update_status(self, status):
        self.status_text.set(f"PLC: {status}")

    def update_db_status(self, status):
        self.db_status_text.set(f"DB: {status}")

    def display_received_message(self, message):
        self.received_text.insert(tk.END, message + "\n\n")
        self.received_text.yview(tk.END)   # Scroll to the end

    def display_sent_message(self, message):
        self.sent_text.insert(tk.END, message + "\n\n")
        self.sent_text.yview(tk.END)   # Scroll to the end

    def clear_messages(self):
        self.received_text.delete(1.0, tk.END)
        self.sent_text.delete(1.0, tk.END)

    def set_connection_status(self, is_connected):
        self.is_connected = is_connected

    def blink_circle(self):
        if self.is_connected:
            color = "green" if self.blinking_state else "yellow"
        else:
            color = "red" if self.blinking_state else "yellow"
        self.canvas.itemconfig(self.blinking_circle, fill=color)
        self.blinking_state = not self.blinking_state
        self.master.after(500, self.blink_circle)   # Toggle every 500 milliseconds

class TCPClient:
    """
    Handles TCP/IP communication with the PLC (as server for incoming data).
    """
    def __init__(self, server_ip, server_port, db_config, gui=None):
        """
        Initializes the TCPClient as a server listening for PLC connections.

        in:
            server_ip (str): The IP address for the server to listen on.
            server_port (int): The port number for the server to listen on.
            db_config (dict): Database configuration details.
            gui (GUI): The GUI object for displaying data.
        """
        self.server_ip = server_ip
        self.server_port = server_port
        self.client_socket = None   # Socket for communication with PLC
        self.buffer = b''
        self.packet_handler = PacketHandler(db_config, gui) # Pass gui to PacketHandler
        self.server_socket = None
        self.gui = gui   # Reference to the GUI object
        self._initialize_server()

    def _initialize_server(self):
        """
        Initializes the server socket for listening.
        """
        try:
            self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.server_socket.bind((self.server_ip, self.server_port))
            self.server_socket.listen()
            print(f"Server listening on {self.server_ip}:{self.server_port}")
            if self.gui:
                self.gui.update_status(f"Listening on {self.server_ip}:{self.server_port}")
        except socket.error as e:
            print(f"Error initializing server on {self.server_ip}:{self.server_port}: {e}")
            if self.gui:
                self.gui.update_status(f"Error initializing server: {e}")

    def accept_connection(self):
        """
        Accepts an incoming connection from the PLC.
        Returns a new socket object and the address of the client (PLC).
        """
        if self.server_socket:
            try:
                self.client_socket, client_address = self.server_socket.accept()
                print(f"PLC connected from: {client_address}")
                if self.gui:
                    self.gui.update_status(f"Connected from: {client_address}")
                    self.gui.set_connection_status(True)
                return self.client_socket, client_address
            except socket.error as e:
                print(f"Error accepting connection: {e}")
                if self.gui:
                    self.gui.update_status(f"Error accepting connection: {e}")
                    self.gui.set_connection_status(False)
                return None, None
        else:
            print("Server socket not initialized.")
            if self.gui:
                self.gui.update_status("Server socket not initialized.")
            return None, None

    def send_data(self, data):
        """
        Sends data to the PLC.

        in:
            data (bytes): The data to send.
        """
        if self.client_socket:
            try:
                self.client_socket.sendall(data)
                print("Data sent to PLC.")

            except socket.error as e:
                print(f"Error sending data to PLC: {e}")
                self.close()
        else:
            print("No connection established with PLC to send data.")
            if self.gui:
                self.gui.update_status("No connection to PLC.")

    def receive_data(self):
        """
        Receives data from the PLC and adds it to the buffer.
        """
        if self.client_socket:
            try:
                data = self.client_socket.recv(4096)   # Adjust buffer size as needed
                if not data:
                    print("PLC closed the connection.")
                    if self.gui:
                        self.gui.update_status("PLC connection closed.")
                        self.gui.set_connection_status(False)
                    return False   # Indicate connection closed
                self.buffer += data
                return True   # Data received successfully
            except socket.error as e:
                print(f"Error receiving data from PLC: {e}")
                if self.gui:
                    self.gui.update_status(f"Error receiving data: {e}")
                    self.gui.set_connection_status(False)
                self.close()
                return False   # Indicate an error occurred
        else:
            print("No connection established with PLC to receive data.")
            if self.gui:
                self.gui.update_status("No connection to PLC.")
                self.gui.set_connection_status(False)
            return False

    def process_data(self):
        """
        Processes complete packets from the buffer.
        """
        while True:
            if not self.client_socket:
                break

            start_index = self.buffer.find(b'\xFF\xFF\xFF\xFF')   # Find packet start
            if start_index == -1:
                break   # No start marker found

            # Check if we have enough data to read the length
            if start_index + 10 > len(self.buffer):
                break   # Not enough data for length

            pack_length = struct.unpack(">H", self.buffer[start_index + 8:start_index + 10])[0]

            # Check if we have the complete packet
            if start_index + pack_length > len(self.buffer):
                break   # Incomplete packet

            packet_data = self.buffer[start_index:start_index + pack_length]
            self.buffer = self.buffer[start_index + pack_length:]   # Remove processed packet

            hex_message = packet_data.hex()
            result = self.packet_handler.receive_and_process_packet(hex_message)
            print("The Data received from PLC:")
            print(result)
            if self.gui:
                self.gui.display_received_message(str(result))   # Display received message in the GUI
            if result and 'telegrams' in result:
                for telegram in result['telegrams']:
                    if telegram.get('tel_type') == 5:   # Check if it's a Destination Request telegram
                        if 'barcode' in telegram and telegram['barcode']:
                            # Assuming index_nr is also available in the telegram for Destination Return packet
                            index_id = telegram.get('index_nr')   # Get index_nr
                            barcode = telegram['barcode']
                            if index_id is not None:
                                # Create the destination return packet
                                destination_packet = self.packet_handler.create_destination_return_packet(index_id, barcode)
                                # Send the packet to the PLC
                                self.send_data(destination_packet["Packet"])
                                print(destination_packet["Packet_sent"])
                                if self.gui:
                                   self.gui.display_sent_message(str(destination_packet["Packet_sent"]))
                                print(f"Sent Destination Return Packet for Barcode: {barcode} (in response to Destination Request)")
                            else:
                                print(f"Warning: Could not find index_nr in Destination Request telegram for barcode: {barcode}. Cannot send destination return packet.")
            else:
                print("Data processing failed or no telegrams found.")
                if self.gui:
                    self.gui.update_status("Data processing failed or no telegrams found.")

    def run(self):
        """
        Runs the PLC server, continuously accepting connections and processing data.
        """
        if not self.server_socket:
            return

        try:
            while True:
                client_socket, client_address = self.accept_connection()
                if client_socket:
                    try:
                        while True:
                            if not self.receive_data():
                                break
                            self.process_data()
                    except Exception as e:
                        print(f"Error handling client: {e}")
                        if self.gui:
                            self.gui.update_status(f"Error handling client: {e}")
                    finally:
                        self.close()
                time.sleep(0.1)   # Small delay
        except KeyboardInterrupt:
            print("Server shutting down...")
            if self.gui:
                self.gui.update_status("Server shutting down...")
        finally:
            self.close_server()

    def close(self):
        """
        Closes the TCP/IP connection with the PLC.
        """
        try:
            if self.client_socket:
                self.client_socket.close()
                print("Connection with PLC closed.")
        except socket.error as e:
            print(f"Error closing connection with PLC: {e}")
            if self.gui:
                self.gui.update_status(f"Error closing PLC connection: {e}")
                self.gui.set_connection_status(False)
        finally:
            self.client_socket = None

    def close_server(self):
        """
        Closes the server socket.
        """
        if self.server_socket:
            try:
                self.server_socket.close()
                print("Server socket closed.")
                if self.gui:
                    self.gui.update_status("Server socket closed.")
            except socket.error as e:
                print(f"Error closing server socket: {e}")
                if self.gui:
                    self.gui.update_status(f"Error closing server socket: {e}")
            finally:
                self.server_socket = None

class DataProcessor:
    """
    Handles reading data from the MySQL database.
    """
    def __init__(self, db_config, gui=None): # Accept gui object
        """
        Initializes the DataProcessor with the database configuration.

        in:
            db_config (dict): A dictionary containing the database connection parameters
                               ('host', 'user', 'password', 'database', 'port').
            gui (GUI): The GUI object for updating status.
        """
        self.db_config = db_config
        self.mydb = None
        self.cursor = None
        self.gui = gui
        self._connect()

    def _connect(self):
        """Establishes a connection to the MySQL database."""
        try:
            self.mydb = mysql.connector.connect(**self.db_config)
            if self.mydb.is_connected():
                print("Connected to MySQL database.")
                if self.gui:
                    self.gui.update_db_status("Connected")
                self.cursor = self.mydb.cursor()
            else:
                if self.gui:
                    self.gui.update_db_status("Not Connected")
        except mysql.connector.Error as err:
            print(f"Error connecting to MySQL: {err}")
            if self.gui:
                self.gui.update_db_status(f"Error: {err}")
            self.mydb = None
            self.cursor = None

    def _reconnect(self):
        """Attempts to reconnect to the database."""
        if not self.mydb or not self.mydb.is_connected():
            print("Attempting to reconnect to MySQL database...")
            self._connect()

    def get_destination_data(self, barcode):
        """
        Retrieves destination number and label required from the database based on the barcode.

        in:
            barcode (str): The barcode to look up in the database.

        out:
            tuple: A tuple containing (destination_nr, label_required) or None if not found or error.
                   destination_nr (str): The destination number (assuming it's in destination1).
                   label_required (bool): True if labeling is required, False if not.
        """
        
        self._connect()                         #tried connecting to the database again find a solution to reconnect it, modify reconnect function
        if not self.mydb or not self.mydb.is_connected() or not self.cursor:
            print("Error: Not connected to the database.")
            return None

        query = "SELECT SQL_NO_CACHE destination1, label_required FROM OrderInformation WHERE barcode = %s"
        try:
            self.cursor.execute(query, (barcode,))
            result = self.cursor.fetchone()
            
            if result:
                destination_nr = result[0]
                label_required = bool(result[1])
                print (f"Executing SQL Query: {query} with value: {barcode}")
                return destination_nr, label_required
            else:
                print(f"Info: Barcode '{barcode}' not found in the database.")
                return None
        except mysql.connector.Error as err:
            print(f"Error querying database: {err}")
            # Optionally attempt to reconnect on query error as well
            self._reconnect()
            return None

    def close_connection(self):
        """Closes the connection to the MySQL database."""
        if self.mydb and self.mydb.is_connected():
            self.cursor.close()
            self.mydb.close()
            print("MySQL connection closed.")
            if self.gui:
                self.gui.update_db_status("Disconnected")
            self.mydb = None
            self.cursor = None
        elif self.gui:
            self.gui.update_db_status("Not Connected")

class PacketHandler:
    """
    Handles the creation and processing of packets.
    """
    def __init__(self, db_config, gui=None): # Accept gui object
        """
        Initializes the PacketHandler.
        """
        self.packet_number = 0   # Initialize packet number
        self.data_processor = DataProcessor(db_config, gui)   # Initialize DataProcessor with db config and gui

    def _increment_packet_number(self):
        """
        Increments the packet number.
        """
        self.packet_number = (self.packet_number + 1) % 60000   # Increment and loop within range
        if self.packet_number == 0:
            self.packet_number = 1   # Ensure it starts from 1

    def date_and_time(self):
        now = datetime.datetime.now()

        year = now.year
        month = now.month
        day = now.day
        hour = now.hour
        minute = now.minute
        second = now.second
        millisecond_scaled = int(now.microsecond / 1000 / 4)   # Scale to fit in 1 byte (0-249)

        packed_time = struct.pack(">HBBBBBB", year, month, day, hour, minute, second, millisecond_scaled)

        return packed_time

    def create_destination_return_packet(self, index_id, barcode):
        """
        Creates a Destination Return packet (WCS -> PLC).

        in:
            index_id (int): Track ID.
            barcode (str): Barcode information.

        out:
            bytes: The Destination Return packet as bytes.
        """
        self._increment_packet_number()   # Increment packet number
        time_stamp = self.date_and_time()
        packet_sent = {}

        # Get destination data from the database
        destination_data = self.data_processor.get_destination_data(barcode)
        if destination_data:
            destination1, label_required = destination_data
        else:
            # Handle the case where barcode is not found
            destination1 = "0"   # Or a default destination
            label_required = False   # Or a default label action

        pack_head = b'\xFF\xFF\xFF\xFF'   # 4 bytes
        pack_nr = self.packet_number   # Use the incremented packet number
        pack_length = 100   #  Adjust as needed
        pack_ack = 0
        sender_id = 4
        receiver_id = 20
        time = time_stamp   # b'\x00\x00\x00\x00\x00\x00\x00\x00'   # Example time need to work with the same as PLC time stamp

        tel_head = b'\xFA\xFA'   # 2 bytes
        tel_type = 6   # Destination returns
        tel_length = 60   # 60 bytes
        dest_type = 0   # optional
        dest_area_id1 = 0   # Not used
        dest_area_id2 = 0   # Not used
        spare1 = 0
        storage_type = 0   # Example
        storage_status = 0   # Example
        filler = b'\x00' * 6   # 6 bytes

        # Pack barcode (24 bytes)
        barcode_bytes = barcode.encode('ascii')
        if len(barcode_bytes) > 24:
            barcode_bytes = barcode_bytes[:24]   # Truncate if too long
        barcode_bytes = barcode_bytes.ljust(24, b'\x00')   # Pad if too short

        tel_end = b'\xEA\xEA'   # 2 bytes
        pack_end = b'\xEE\xEE\xEE\xEE'   # 4 bytes

        # Use the retrieved destination data
        destination2 = "0"   # Or another destination if needed
        label_request = 1 if label_required else 0
        label_check = 2   # Or get this from the database if needed

        # Save to Packet sent dictionary
        packet_sent["pack_head"] = pack_head.hex()
        packet_sent["pack_nr"] = pack_nr
        packet_sent["pack_length"] = pack_length
        packet_sent["pack_ack"] = pack_ack
        packet_sent["sender_id"] = sender_id
        packet_sent["receiver_id"] = receiver_id
        packet_sent["Time_stamp"] = time_stamp.hex()
        packet_sent["tel head"] = tel_head.hex()
        packet_sent["tel_type"] = tel_type
        packet_sent["tel_length"] = tel_length
        packet_sent["index_id"] = index_id
        packet_sent["dest_type"] = dest_type
        packet_sent["destination1"] = destination1
        packet_sent["destination2"] = destination2
        packet_sent["dest_area_id1"] = dest_area_id1
        packet_sent["dest_area_id2"] = dest_area_id2
        packet_sent["storage_type"] = storage_type
        packet_sent["storage_status"] = storage_status
        packet_sent["label_request"] = label_request
        packet_sent["label_check"] = label_check
        packet_sent["Barcode"] = barcode_bytes.decode('utf-8', errors='replace').strip('\0')

        packet = pack_head + \
            struct.pack(">I", pack_nr) + \
            struct.pack(">H", pack_length) + \
            struct.pack(">H", 0) + \
            struct.pack(">I", pack_ack) + \
            struct.pack(">H", 0) + \
            struct.pack(">H", sender_id) + \
            struct.pack(">H", receiver_id) + \
            struct.pack(">H", 0) + \
            struct.pack(">H", 0) + \
            struct.pack(">H", 0) + \
            time + \
            tel_head + \
            struct.pack(">H", tel_type) + \
            struct.pack(">H", tel_length) + \
            struct.pack(">H", index_id) + \
            struct.pack(">H", dest_type) + \
            struct.pack(">H", int(destination1)) + \
            struct.pack(">H", int(destination2)) + \
            struct.pack(">H", dest_area_id1) + \
            struct.pack(">H", dest_area_id2) + \
            struct.pack(">H", spare1) + \
            struct.pack(">H", storage_type) + \
            struct.pack(">H", storage_status) + \
            struct.pack(">H", label_request) + \
            struct.pack(">H", label_check) + \
            filler + \
            barcode_bytes + \
            tel_end + \
            pack_end

        return {"Packet": packet, "Packet_sent": packet_sent}

    def receive_and_process_packet(self, hex_message):
        """
        Receives a hexadecimal message, validates it, and extracts packet and telegram data.

        in:
            hex_message (str): The received hexadecimal message string.

        out:
            dict: A dictionary containing the extracted packet data and a list of telegrams,
                  or None if packet validation fails.
        """
        try:
            message_bytes = bytes.fromhex(hex_message)
            packet_data = {}   # Dictionary to store packet-level data
            telegrams = []   # List to store extracted telegrams
            # 1. Unpack packet header
            pack_head = message_bytes[0:4]
            pack_nr = struct.unpack(">I", message_bytes[4:8])[0]
            pack_length = struct.unpack(">H", message_bytes[8:10])[0]
            pack_ack = struct.unpack(">I", message_bytes[12:16])[0]
            sender_id = struct.unpack(">H", message_bytes[18:20])[0]
            receiver_id = struct.unpack(">H", message_bytes[20:22])[0]
            time_bytes = message_bytes[28:36]
            pack_end = message_bytes[pack_length - 4:pack_length]

            # 2. Validation
            if pack_head != b'\xFF\xFF\xFF\xFF':
                print("Error: Invalid packet header")
                return None
            if pack_end != b'\xEE\xEE\xEE\xEE':
                print("Error: Invalid packet end")
                return None
            if pack_length != len(message_bytes):
                print("Error: Packet length mismatch")
                return None

            # 3. Store packet-level data
            packet_data["pack_head"] = pack_head.hex()
            packet_data["pack_nr"] = pack_nr
            packet_data["pack_length"] = pack_length
            packet_data["pack_ack"] = pack_ack
            packet_data["sender_id"] = sender_id
            packet_data["receiver_id"] = receiver_id
            packet_data["time"] = time_bytes.hex()

            current_position = 36   # Start of the first telegram data

            # 4. Loop through telegrams
            while current_position < pack_length - 4:   # While within packet data
                try:
                    # 5. Extract telegram header
                    tel_head = message_bytes[current_position:current_position + 2]
                    tel_type = struct.unpack(">H", message_bytes[current_position + 2:current_position + 4])[0]
                    tel_length = struct.unpack(">H", message_bytes[current_position + 4:current_position + 6])[0]
                    tel_end = message_bytes[current_position + tel_length - 2:current_position + tel_length]

                    # 6. Telegram Validation
                    if tel_head != b'\xFA\xFA':
                        print("Error: Invalid telegram header")
                        break   # Or handle as needed (e.g., skip to next telegram)
                    if tel_end != b'\xEA\xEA':
                        print("Error: Invalid telegram end")
                        break
                    if tel_length != 60:   # Assuming telegram length is 60 bytes
                        print("Error: Telegram length mismatch")
                        break

                    telegram_data = {
                        "tel_head": tel_head.hex(),
                        "tel_type": tel_type,
                        "tel_length": tel_length,
                    }

                    # 7. Extract telegram data based on type (same as before, but using current_position)
                    if tel_type == 1:   # Heartbeat
                        telegram_data["tel_data"] = "Heartbeat"
                    elif tel_type == 3:   # Barcode Scan report
                        telegram_data["index_nr"] = struct.unpack(">H", message_bytes[current_position + 6:current_position + 8])[0]
                        telegram_data["bcr_nr"] = struct.unpack(">H", message_bytes[current_position + 8:current_position + 10])[0]
                        telegram_data["current_dest"] = struct.unpack(">H", message_bytes[current_position + 10:current_position + 12])[0]
                        telegram_data["storage_type"] = struct.unpack(">H", message_bytes[current_position + 20:current_position + 22])[0]
                        telegram_data["storage_status"] = struct.unpack(">H", message_bytes[current_position + 22:current_position + 24])[0]
                        # calculate barcode start and end position
                        barcode_start = current_position + 34
                        barcode_end = current_position + 58
                        telegram_data["barcode"] = message_bytes[barcode_start:barcode_end].decode('utf-8', errors='replace').strip('\0')
                    elif tel_type == 4:   # Sort report
                        telegram_data["index_nr"] = struct.unpack(">H", message_bytes[current_position + 6:current_position + 8])[0]
                        telegram_data["sort_result"] = struct.unpack(">H", message_bytes[current_position + 8:current_position + 10])[0]
                        telegram_data["assign_dest1"] = struct.unpack(">H", message_bytes[current_position + 10:current_position + 12])[0]
                        telegram_data["assign_dest2"] = struct.unpack(">H", message_bytes[current_position + 12:current_position + 14])[0]
                        telegram_data["execute_dest"] = struct.unpack(">H", message_bytes[current_position + 14:current_position + 16])[0]
                        telegram_data["sort_status"] = struct.unpack(">H", message_bytes[current_position + 16:current_position + 18])[0]
                        telegram_data["unit_nr"] = struct.unpack(">H", message_bytes[current_position + 18:current_position + 20])[0]
                        telegram_data["storage_type"] = struct.unpack(">H", message_bytes[current_position + 20:current_position + 22])[0]
                        telegram_data["storage_status"] = struct.unpack(">H", message_bytes[current_position + 22:current_position + 24])[0]
                        # calculate barcode start and end position
                        barcode_start = current_position + 34
                        barcode_end = current_position + 58
                        telegram_data["barcode"] = message_bytes[barcode_start:barcode_end].decode('utf-8', errors='replace').strip('\0')
                    elif tel_type == 5:   # Destination request
                        telegram_data["index_nr"] = struct.unpack(">H", message_bytes[current_position + 6:current_position + 8])[0]
                        telegram_data["bcr_nr"] = struct.unpack(">H", message_bytes[current_position + 8:current_position + 10])[0]
                        telegram_data["weight"] = struct.unpack(">I", message_bytes[current_position + 10:current_position + 14])[0]
                        telegram_data["volume-length"] = struct.unpack(">H", message_bytes[current_position + 14:current_position + 16])[0]
                        telegram_data["volume-width"] = struct.unpack(">H", message_bytes[current_position + 16:current_position + 18])[0]
                        telegram_data["volume-height"] = struct.unpack(">H", message_bytes[current_position + 18:current_position + 20])[0]
                        telegram_data["storage_type"] = struct.unpack(">H", message_bytes[current_position + 20:current_position + 22])[0]
                        telegram_data["storage_status"] = struct.unpack(">H", message_bytes[current_position + 22:current_position + 24])[0]
                        # calculate barcode start and end position
                        barcode_start = current_position + 34
                        barcode_end = current_position + 58
                        telegram_data["barcode"] = message_bytes[barcode_start:barcode_end].decode('utf-8', errors='replace').strip('\0')
                    elif tel_type == 7:   # Labeling ready
                        telegram_data["index_nr"] = struct.unpack(">H", message_bytes[current_position + 6:current_position + 8])[0]
                        telegram_data["labeler_ready"] = struct.unpack(">H", message_bytes[current_position + 8:current_position + 10])[0]
                        # calculate barcode start and end position
                        barcode_start = current_position + 34
                        barcode_end = current_position + 58
                        telegram_data["barcode"] = message_bytes[barcode_start:barcode_end].decode('utf-8', errors='replace').strip('\0')
                    elif tel_type == 9:   # Labeling completed
                        telegram_data["index_nr"] = struct.unpack(">H", message_bytes[current_position + 6:current_position + 8])[0]
                        telegram_data["labeling_status"] = struct.unpack(">H", message_bytes[current_position + 8:current_position + 10])[0]
                        # calculate barcode start and end position
                        barcode_start = current_position + 34
                        barcode_end = current_position + 58
                        telegram_data["barcode"] = message_bytes[barcode_start:barcode_end].decode('utf-8', errors='replace').strip('\0')
                    else:
                        telegram_data["tel_data"] = "Unknown telegram type"

                    telegrams.append(telegram_data)
                    current_position += tel_length   # Move to the next telegram
                except struct.error as e:
                    print(f"Error decoding telegram data: {e}")
                    break   # Stop processing if there's a telegram error

            return {"packet_data": packet_data, "telegrams": telegrams}

        except ValueError as e:
            print(f"Error processing hex message: {e}")
            return None

if __name__ == "__main__":
    SERVER_IP = "192.168.1.30"   # The IP address of the machine running the Python script (WCS Server)
    SERVER_PORT = 3000       # The port number to listen on (WCS Server Port)
    DB_CONFIG = {
        'host': '127.0.0.1',
        'user': 'root',
        'password': 'Aa@123456',
        'database': 'wcsdata',
       # 'port': 3306  # Add the port number
    }

    root = tk.Tk()  
    gui = GUI(root)
    client = TCPClient(SERVER_IP, SERVER_PORT, DB_CONFIG, gui)

    # Run the TCP client in a separate thread to avoid blocking the GUI
    import threading
    client_thread = threading.Thread(target=client.run)
    client_thread.daemon = True   # To ensure the thread exits when the main program exits
    client_thread.start()

    root.mainloop()