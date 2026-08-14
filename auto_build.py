import os
import time
import subprocess

TARGET_FILE = "downloader.py"
ICON_FILE = "images.ico"

def get_file_time():
    if os.path.exists(TARGET_FILE):
        return os.path.getmtime(TARGET_FILE)
    return 0

if __name__ == "__main__":
    os.system("cls" if os.name == "nt" else "clear")
    print("==================================================")
    print("  АВТО-СБОРЩИК `.EXE` УСПЕШНО ЗАПУЩЕН И РАБОТАЕТ  ")
    print("==================================================")
    print(f"Слежу за файлом: {TARGET_FILE}")
    print("Просто нажмите Ctrl+S в VS Code, и новый .exe соберется сам.")
    print("--------------------------------------------------")

    last_modified_time = get_file_time()

    try:
        while True:
            time.sleep(1)
            current_modified_time = get_file_time()
            
            if current_modified_time != last_modified_time:
                last_modified_time = current_modified_time
                print("\n[ИЗМЕНЕНИЕ!] Код сохранен. Начинаю компиляцию...")
                
                cmd = f'python -m PyInstaller --noconsole --noconfirm --onefile --icon="{ICON_FILE}" {TARGET_FILE}'

                result = subprocess.run(cmd, shell=True)
                
                if result.returncode == 0:
                    print("[УСПЕХ] Новый .exe готов в папке dist!")
                else:
                    print("[ОШИБКА] Не удалось собрать .exe. Проверьте консоль.")
                print("Продолжаю следить за кодом...")
                
    except KeyboardInterrupt:
        print("\nАвто-сборщик остановлен.")
