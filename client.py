import socket
import threading
import sys
import os # Cần import os để có thể thoát chương trình khi cần

HEADER = 1024
PORT = 5050
SERVER = "127.0.0.1"   # đổi IP nếu server chạy máy khác
ADDR = (SERVER, PORT)
FORMAT = "utf-8"
DISCONNECT_MESSAGE = "!DISCONNECT"

# Biến global cho socket và nickname
client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
nickname = None


def get_valid_nickname():
    global nickname
    
    try:
        client.connect(ADDR)
    except ConnectionRefusedError:
        print("[ERROR] Không thể kết nối đến Server.")
        sys.exit()
    except Exception as e:
        print(f"[ERROR] Lỗi kết nối: {e}")
        sys.exit()

    while True:
        current_nickname = input("Nhập tên: ")
        if not current_nickname:
            print("Tên không được để trống.")
            continue
            
        try:
            # 1. Gửi nickname đến server
            client.send(current_nickname.encode(FORMAT))
            
            # 2. Chờ phản hồi từ server
            response = client.recv(HEADER).decode(FORMAT)

            if response == "NICK_TAKEN":
                # Tên trùng, yêu cầu nhập lại
                print("[SYSTEM] Tên đã tồn tại. Vui lòng chọn tên khác.")
                continue
            
            elif response == "NICK_ACCEPTED":
                # Tên hợp lệ, lưu và thoát vòng lặp
                nickname = current_nickname
                print(f"[SYSTEM] Đã tham gia phòng chat với tên: {nickname}")
                return True
                
            else:
                # Xử lý các phản hồi khác (nếu có lỗi logic từ server)
                print(f"[ERROR] Phản hồi không mong muốn từ Server: {response}")
                client.close()
                return False
                
        except Exception as e:
            print(f"[ERROR] Mất kết nối khi xác thực tên: {e}")
            client.close()
            return False

def receive_messages():
    while True:
        try:
            msg = client.recv(HEADER).decode(FORMAT)
            if msg:
                print("\n" + msg)
        except:
            print("[ERROR] Mất kết nối với server.")
            client.close()
            # Buộc thoát chương trình
            sys.stdout.flush() 
            os._exit(1)
            break


def send_messages():
    while True:
        try:
            msg = input()
            client.send(msg.encode(FORMAT))
            if msg == DISCONNECT_MESSAGE:
                client.close()
                break
        except:
            break
    
    # Buộc thoát chương trình sau khi gửi kết thúc
    sys.stdout.flush() 
    os._exit(0)


if get_valid_nickname():
    # Chạy 2 luồng song song sau khi tên đã hợp lệ
    receive_thread = threading.Thread(target=receive_messages, daemon=True)
    receive_thread.start()

    send_thread = threading.Thread(target=send_messages)
    send_thread.start()
    
    # Giữ luồng chính chạy cho đến khi luồng gửi kết thúc
    send_thread.join()