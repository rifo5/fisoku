"""FişOku'yu başlatır.

    python calistir.py              bu bilgisayarda aç
    python calistir.py --telefon    aynı Wi-Fi'daki telefondan da aç
    python calistir.py --demo       örnek harcamalarla dolu ayrı bir veritabanı kullan
"""
from __future__ import annotations

import argparse
import os
import socket
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path


def bos_port(adres: str, ilk: int) -> int:
    for port in range(ilk, ilk + 20):
        with socket.socket() as s:
            try:
                s.bind((adres, port))
                return port
            except OSError:
                continue
    sys.exit(f"{ilk}-{ilk + 19} arasında boş port bulunamadı.")


def yerel_ip() -> str:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("192.0.2.1", 9))           # veri göndermez, yalnızca hangi ağ kartının kullanıldığını öğrenir
            return s.getsockname()[0]
        except OSError:
            return "127.0.0.1"


def telefon_engelli_mi() -> bool:
    """Windows, telefondan gelen bağlantıyı engelliyor mu? (Ortak ağ ya da eksik güvenlik duvarı izni)"""
    if sys.platform != "win32":
        return False
    komut = ("$a = Get-NetConnectionProfile | Where-Object IPv4Connectivity -eq Internet | Select-Object -First 1;"
             "$k = Get-NetFirewallRule -DisplayName 'FisOku (telefon)' -ErrorAction SilentlyContinue;"
             "if ($a.NetworkCategory -eq 'Public' -or -not $k) { 'engelli' }")
    try:
        s = subprocess.run(["powershell", "-NoProfile", "-Command", komut], capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return "engelli" in s.stdout


def tarayici_ac(url: str, port: int) -> None:
    for _ in range(100):
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", port)) == 0:
                webbrowser.open(url)
                return
        time.sleep(0.2)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description="FişOku - fişten otomatik bütçe takibi")
    p.add_argument("--telefon", action="store_true", help="aynı Wi-Fi'daki cihazlara aç")
    p.add_argument("--demo", action="store_true", help="örnek verilerle aç (kendi kayıtlarına dokunmaz)")
    p.add_argument("--port", type=int, default=8000)
    p.add_argument("--tarayici-acma", action="store_true")
    a = p.parse_args()

    if a.demo:
        os.environ["FISOKU_VERI"] = str(Path(__file__).resolve().parent / "veri-demo")
        from araclar.demo_veri import doldur
        doldur()

    adres = "0.0.0.0" if a.telefon else "127.0.0.1"
    port = bos_port(adres, a.port)
    print(f"\n  FişOku çalışıyor:  http://127.0.0.1:{port}")
    if a.telefon:
        print(f"  Telefondan aç:     http://{yerel_ip()}:{port}   (aynı Wi-Fi'da olmalı)")
        print("  Dikkat: bu modda aynı ağdaki herkes harcamalarını görebilir. Yalnızca evdeki ağda kullan.")
        if telefon_engelli_mi():
            print("\n  Windows şu an telefondan bağlanmayı engelliyor olabilir.")
            print("  Telefonda sayfa açılmazsa telefon-izni.bat dosyasına çift tıkla.")
    print("  Kapatmak için bu pencerede Ctrl+C'ye bas.\n")
    if not a.tarayici_acma:
        threading.Thread(target=tarayici_ac, args=(f"http://127.0.0.1:{port}", port), daemon=True).start()

    import uvicorn
    uvicorn.run("app.main:app", host=adres, port=port, log_level="warning")


if __name__ == "__main__":
    main()
