import socket
import threading
import os
import sys

HEADER = 1024
PORT = 5050
SERVER = "127.0.0.1"
ADDR = (SERVER, PORT)
FORMAT = "utf-8"
DISCONNECT_MESSAGE = "!DISCONNECT"

server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
server.bind(ADDR)

clients = {}  # {conn: nickname}


def broadcast(msg, _conn=None):
    for conn in list(clients.keys()):
        if conn != _conn:
            try:
                conn.send(msg.encode(FORMAT))
            except:
                conn.close()
                if conn in clients:
                    del clients[conn]


def send_private(sender, target_name, msg):
    target_conn = None
    for conn, name in clients.items():
        if name == target_name:
            target_conn = conn
            break

    if target_conn:
        try:
            target_conn.send(f"[PM từ {sender}]: {msg}".encode(FORMAT))
        except:
            target_conn.close()
            if target_conn in clients:
                del clients[target_conn]
    else:
        # Người nhận không tồn tại
        for conn, name in clients.items():
            if name == sender:
                conn.send(f"[SYSTEM] Không tìm thấy người dùng {target_name}".encode(FORMAT))


def list_online():
    return ", ".join(clients.values()) if clients else "Không có ai online."


def notify_online():
    online_list = f"\n[SYSTEM] Người dùng đang online: {list_online()}"
    broadcast(online_list)
    print(online_list)


def is_username_taken(nickname):
    return nickname in clients.values()

def handle_client(conn, addr):
    print(f"[NEW CONNECTION] {addr} connected.")
    nickname = None

    while True:
        try:
            # Nhận nickname từ client
            current_nickname = conn.recv(HEADER).decode(FORMAT).strip()
            
            if not current_nickname:
                conn.close()
                return # Client ngắt kết nối trước khi gửi tên

            if is_username_taken(current_nickname):
                # Tên bị trùng: gửi thông báo yêu cầu client nhập lại
                conn.send("NICK_TAKEN".encode(FORMAT))
                continue # Quay lại đầu vòng lặp để chờ tên mới
            else:
                # Tên hợp lệ: gửi xác nhận và lưu tên
                nickname = current_nickname
                conn.send("NICK_ACCEPTED".encode(FORMAT))
                break 
        except:
            # Lỗi trong quá trình nhập tên
            conn.close()
            return
    
    clients[conn] = nickname
    print(f"[SYSTEM] {nickname} đã tham gia phòng chat.")

    conn.send(f"[SYSTEM] Bạn đã tham gia phòng chat với tên {nickname}".encode(FORMAT))
    broadcast(f"[SYSTEM] {nickname} đã tham gia phòng chat.", conn)
    notify_online()  # cập nhật danh sách online

    while True:
        try:
            msg = conn.recv(HEADER).decode(FORMAT)
            if not msg:
                break

            if msg == DISCONNECT_MESSAGE:
                print(f"[SYSTEM] {nickname} đã thoát phòng chat.")
                broadcast(f"[SYSTEM] {nickname} đã thoát phòng chat.", conn)
                break
            elif msg == "!online":
                conn.send(f"[SYSTEM] Người dùng đang online: {list_online()}".encode(FORMAT))
            elif msg.startswith("@"):
                try:
                    parts = msg.split(" ", 1)
                    target_name = parts[0][1:]
                    pm_msg = parts[1]

                    print(f"[PM] {nickname} -> {target_name}: {pm_msg}")

                    send_private(nickname, target_name, pm_msg)

                    conn.send(f"[PM tới {target_name}]: {pm_msg}".encode(FORMAT))
                except:
                    conn.send("[SYSTEM] Sai cú pháp. Dùng: @tên_người_dùng nội_dung".encode(FORMAT))
            else:
                print(f"[{nickname}] {msg}")
                broadcast(f"{nickname}: {msg}", conn)
        except:
            break

    # Khi client thoát hoặc mất kết nối
    if conn in clients:
        del clients[conn]
    conn.close()
    print(f"[CLOSED] {nickname} đã rời phòng chat.")
    broadcast(f"[SYSTEM] {nickname} đã rời phòng chat.")
    notify_online()

def close_all_clients():
    global clients
    shutdown_message = "[SYSTEM] Server đang tắt. Bạn sẽ bị ngắt kết nối."
    
    # Tạo bản sao danh sách để tránh lỗi khi thay đổi kích thước trong khi lặp
    clients_copy = list(clients.keys()) 
    
    for conn in clients_copy:
        try:
            conn.send(shutdown_message.encode(FORMAT))
            conn.close() 
            # Xóa khỏi dictionary
            if conn in clients:
                del clients[conn]
        except:
            pass # Bỏ qua lỗi nếu socket đã đóng
    clients.clear()
    print("[SYSTEM] Đã đóng tất cả kết nối Client và xóa danh sách quản lý!")    

def remove_client_by_conn(conn):
    """Xóa client khỏi danh sách và thông báo sau khi bị ngắt kết nối."""
    if conn in clients:
        nickname = clients[conn]
        del clients[conn]
        try:
            conn.close()
        except:
            pass
        
        print(f"[CLOSED] {nickname} đã bị xóa khỏi danh sách.")
        # Thông báo đến các client khác
        broadcast(f"[SYSTEM] {nickname} đã rời phòng chat.", None) 
        notify_online()
        return nickname
    return None

def kick_client(target_name):
    """Tìm và ngắt kết nối client theo tên (@quit <nickname>)."""
    target_conn = None
    
    # 1. Tìm socket của người dùng dựa trên tên
    for conn, name in clients.items():
        if name == target_name:
            target_conn = conn
            break
            
    if target_conn:
        # 2. Gửi thông báo đến client bị kick
        kick_message = "[SYSTEM] BẠN ĐÃ BỊ SERVER NGẮT KẾT NỐI."
        try:
            target_conn.send(kick_message.encode(FORMAT))
        except:
            pass 
            
        # 3. Xóa và thông báo đến mọi người
        remove_client_by_conn(target_conn)
        print(f"[ADMIN] Đã KICK thành công người dùng: {target_name}")
        return True
    else:
        print(f"[ADMIN ERROR] Không tìm thấy người dùng online có tên: {target_name}")
        return False

def handle_server_input():
    """Chạy trong luồng riêng để nhận lệnh từ màn hình console Server."""
    while True:
        try:
            # Dùng sys.stdin.readline để tránh bị blocking I/O
            command = sys.stdin.readline().strip() 
        except EOFError:
            break
        
        # --- Xử lý lệnh Quản trị ---
        if command.lower() == "/shutdown":
            print("[ADMIN] Lệnh /shutdown được nhận.")
            sys.exit() 
            break
            
        elif command.lower().startswith("@quit "):
            try:
                # Tách lệnh: @quit | Tên người dùng
                parts = command.split(' ', 1)
                target_name = parts[1].strip()
                kick_client(target_name)
            except IndexError:
                print("[ADMIN ERROR] Sai cú pháp. Dùng: @quit <Tên người dùng>")
            
        elif command.lower() == "/online":
             print(f"[SERVER] Người dùng online: {', '.join(clients.values())}")
             
        elif command:
             print(f"[SERVER] Lệnh không hợp lệ: {command}")

def start():
    server.listen()
    print(f"[STARTING] Server is starting...")
    print(f"[LISTENING] Server is listening on {SERVER}:{PORT}")
    # KHỞI ĐỘNG LUỒNG XỬ LÝ LỆNH ADMIN
    command_thread = threading.Thread(target=handle_server_input, daemon=True)
    command_thread.start()
    try:
        while True:
            conn, addr = server.accept()
            thread = threading.Thread(target=handle_client, args=(conn, addr))
            thread.start()
            print(f"[ACTIVE CONNECTIONS] {threading.active_count() - 1}")
    except KeyboardInterrupt:
        print("\n[SHUTDOWN] Bắt tín hiệu Ctrl+C. Đang tắt Server...")
        
    except Exception as e:
        print(f"[ERROR] Lỗi không mong muốn: {e}")
        
    finally:
        # Quy trình tắt máy chính thức
        server.close() # Ngừng lắng nghe
        close_all_clients() # Đóng các kết nối đang hoạt động
        print("[SHUTDOWN] Server đã tắt hoàn toàn.")
    

print("[RUNNING] Chat server is running...")
start()