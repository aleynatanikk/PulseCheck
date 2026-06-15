"""
Hibrit ağ taraması: socket + zeroconf (mDNS/Bonjour) + Windows ARP tablosu.
iPhone/Apple cihazları agresif mDNS ile; MAC adresleri scapy yerine arp -a ile.
"""
import re
import socket
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from typing import Callable, Dict, List, Optional, Set

try:
    from zeroconf import IPVersion, ServiceBrowser, ServiceStateChange, Zeroconf  # type: ignore[import]
except Exception:  # noqa: BLE001
    Zeroconf = ServiceBrowser = ServiceStateChange = None  # type: ignore[assignment]


@dataclass
class DiscoveredDevice:
    ip: str
    mac: str
    name: str


def _normalize_mac(mac: str) -> str:
    """MAC'i xx-xx-xx-xx-xx-xx formatına getirir (gelen : veya - fark etmez)."""
    mac = mac.strip().upper()
    if ":" in mac:
        return mac.replace(":", "-")
    return mac


def _get_windows_arp_table(subnet_prefix: str) -> Dict[str, str]:
    """
    Windows 'arp -a' çıktısını okuyup IP -> MAC sözlüğü döner.
    Türkçe/İngilizce ve farklı boşluk formatlarına uyumlu; MAC tire veya iki nokta üst üste kabul edilir.
    """
    result: Dict[str, str] = {}
    if sys.platform != "win32":
        return result
    try:
        out = subprocess.run(
            ["arp", "-a"],
            capture_output=True,
            text=True,
            timeout=5,
            creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0,
        )
        if out.returncode != 0 or not out.stdout:
            return result
        # IP: dört oktet (subnet ile başlayan)
        ip_re = re.compile(r"\b(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})\b")
        # MAC: 6 çift hex, aralarında - veya : (Windows hem - hem : kullanabiliyor)
        mac_re = re.compile(r"\b([0-9a-fA-F]{2}[-:]){5}[0-9a-fA-F]{2}\b")
        for line in out.stdout.splitlines():
            ip_m = ip_re.search(line)
            mac_m = mac_re.search(line)
            if not ip_m or not mac_m:
                continue
            ip_addr = ip_m.group(1)
            mac = mac_m.group(0)
            if not ip_addr.startswith(subnet_prefix):
                continue
            mac_norm = _normalize_mac(mac)
            if mac_norm in ("FF-FF-FF-FF-FF-FF", "00-00-00-00-00-00"):
                continue
            result[ip_addr] = mac_norm
    except (FileNotFoundError, subprocess.TimeoutExpired, ValueError, OSError):
        pass
    return result


def _check_host_up(ip: str, port: int = 135, timeout: float = 0.4) -> bool:
    """IP'nin verilen portta erişilebilir olup olmadığını dener (TCP connect)."""
    try:
        with socket.create_connection((ip, port), timeout=timeout):
            return True
    except (socket.timeout, ConnectionRefusedError, OSError):
        pass
    return False


def _get_hostname(ip: str, timeout: float = 1.0) -> str:
    """Önce gethostbyaddr, olmazsa getfqdn ile isim döner. İsim yoksa anlamlı etiket."""
    try:
        name, _, _ = socket.gethostbyaddr(ip)
        if name and name != ip and name.strip():
            return name.strip()
    except Exception:
        pass
    try:
        fqdn = socket.getfqdn(ip)
        if fqdn and fqdn != ip and fqdn.strip():
            return fqdn.strip()
    except Exception:
        pass
    # İsim alınamadı; yaygın ağ cihazları için kısa etiket
    try:
        last = int(ip.rsplit(".", 1)[-1])
        if last == 1:
            return "Muhtemel modem/yönlendirici"
        if last == 254:
            return "Muhtemel modem/yönlendirici"
    except (ValueError, IndexError):
        pass
    return "Bilinmeyen Cihaz"


def _scan_one_ip(
    prefix: str,
    last_octet: int,
    ports: List[int],
    connect_timeout: float,
    name_timeout: float,
) -> Optional[DiscoveredDevice]:
    ip = f"{prefix}.{last_octet}"
    up = False
    for port in ports:
        if _check_host_up(ip, port, connect_timeout):
            up = True
            break
    if not up:
        return None
    name = _get_hostname(ip, name_timeout)
    return DiscoveredDevice(ip=ip, mac="N/A", name=name)


class NetworkScanner:
    """
    Socket tabanlı yerel ağ tarayıcı.
    Scapy kullanmaz; Windows'ta admin yetkisi gerektirmez.
    Her bulunan cihaz için callback ile anında bildirim yapılabilir.
    """

    def __init__(self, subnet_prefix: str = "192.168.3") -> None:
        self._prefix = subnet_prefix.strip()
        # 135 (WMI), 80, 445, 443, 22 + Apple: 62078 (lockdownd), 3283 (Net Assistant)
        self._ports = [135, 80, 445, 443, 22, 62078, 3283]

    def scan(
        self,
        on_device: Optional[Callable[[DiscoveredDevice], None]] = None,
        on_error: Optional[Callable[[str], None]] = None,
        connect_timeout: float = 0.4,
        name_timeout: float = 1.0,
        max_workers: int = 30,
    ) -> List[DiscoveredDevice]:
        """
        192.168.3.1 - 255 aralığını tarar.
        Her bulunan cihaz için on_device(device) çağrılır (thread-safe callback).
        Yetki/başka hata olursa on_error(message) çağrılır; program durmaz.
        """
        devices: List[DiscoveredDevice] = []
        seen_ips: Set[str] = set()

        def safe_callback(dev: DiscoveredDevice) -> None:
            if dev.ip in seen_ips:
                return
            seen_ips.add(dev.ip)
            devices.append(dev)
            if on_device:
                try:
                    on_device(dev)
                except Exception:  # noqa: BLE001
                    pass

        # Agresif zeroconf: iPhone/Apple .local isimleri
        zeroconf_names: Dict[str, str] = self._collect_zeroconf_names(on_error)

        try:
            with ThreadPoolExecutor(max_workers=max_workers) as executor:
                futures = {
                    executor.submit(
                        _scan_one_ip,
                        self._prefix,
                        i,
                        self._ports,
                        connect_timeout,
                        name_timeout,
                    ): i
                    for i in range(1, 256)
                }
                for future in as_completed(futures):
                    try:
                        dev = future.result()
                        if dev:
                            name = zeroconf_names.get(dev.ip) or dev.name
                            dev = DiscoveredDevice(ip=dev.ip, mac="N/A", name=name)
                            safe_callback(dev)
                    except PermissionError:
                        if on_error:
                            on_error("Admin yetkisi gerekebilir")
                    except Exception as exc:  # noqa: BLE001
                        if on_error:
                            on_error(str(exc))
        except PermissionError:
            if on_error:
                on_error("Admin yetkisi gerekebilir")
        except Exception as exc:  # noqa: BLE001
            if on_error:
                on_error(str(exc))

        # Socket taramasından sonra ARP tablosunu oku (Windows bağlantılar sonrası önbelleği doldurur)
        arp_table: Dict[str, str] = _get_windows_arp_table(self._prefix)

        # Mevcut cihazlara MAC ata (ARP tablosu tarama sonrası dolu)
        for i, dev in enumerate(devices):
            mac = arp_table.get(dev.ip, "N/A")
            devices[i] = DiscoveredDevice(ip=dev.ip, mac=mac, name=dev.name)

        # Zeroconf'ta bulunup socket'te olmayan cihazlar
        for ip, name in zeroconf_names.items():
            if ip not in seen_ips:
                seen_ips.add(ip)
                devices.append(DiscoveredDevice(ip=ip, mac=arp_table.get(ip, "N/A"), name=name))
                if on_device:
                    try:
                        on_device(devices[-1])
                    except Exception:  # noqa: BLE001
                        pass

        # ARP'ta olup listede olmayan IP'leri ekle
        for ip in arp_table:
            if ip in seen_ips:
                continue
            seen_ips.add(ip)
            name = zeroconf_names.get(ip) or _get_hostname(ip)
            dev = DiscoveredDevice(ip=ip, mac=arp_table.get(ip, "N/A"), name=name)
            devices.append(dev)
            if on_device:
                try:
                    on_device(dev)
                except Exception:  # noqa: BLE001
                    pass
        return devices

    def _collect_zeroconf_names(
        self,
        on_error: Optional[Callable[[str], None]],
    ) -> Dict[str, str]:
        """
        Zeroconf/mDNS ile .local isimlerini toplar (iPhone, iPad, Apple cihazlar).
        Dönen sözlük: IP -> cihaz adı. Socket taramasında bu isimler kullanılır.
        """
        result: Dict[str, str] = {}
        if Zeroconf is None or ServiceBrowser is None or ServiceStateChange is None:
            return result

        subnet_prefix = self._prefix  # örn. "192.168.3"

        def on_service_state_change(
            zeroconf: "Zeroconf",
            service_type: str,
            name: str,
            state_change: "ServiceStateChange",
        ) -> None:
            if state_change != ServiceStateChange.Added:
                return
            try:
                info = zeroconf.get_service_info(service_type, name)
                if not info or not info.addresses:
                    return
                server = (info.server or name).rstrip(".")
                if server.endswith(".local"):
                    server = server[:-6]
                if not server:
                    return
                # Aynı cihaz birden fazla IP ile yayın yapabilir (101 ve 102); hepsine aynı ismi ver
                for raw in info.addresses:
                    if isinstance(raw, bytes) and len(raw) == 4:
                        ip = socket.inet_ntoa(raw)
                        if not ip.startswith(subnet_prefix):
                            continue
                        if ip not in result:
                            result[ip] = server
                        elif any(x in server.lower() for x in ("iphone", "ipad", "apple")):
                            result[ip] = server
            except Exception:  # noqa: BLE001
                pass

        try:
            zc = Zeroconf(ip_version=IPVersion.V4Only)
            # Apple Avcısı: iPhone/iPad ve Apple cihazları için agresif mDNS servis listesi
            types = [
                "_http._tcp.local.",
                "_workstation._tcp.local.",
                "_device-info._udp.local.",
                "_apple-mobdev2._tcp.local.",   # iOS cihazlar
                "_companion-link._tcp.local.",   # Apple Watch / iPhone
                "_hapo._tcp.local.",            # HomeKit / Apple ev aksesuarları
                "_airplay._tcp.local.",         # AirPlay
                "_raop._tcp.local.",            # Remote Audio Output (AirPlay)
                "_sleep-proxy._udp.local.",     # Apple uyku proxy
                "_apple-mobdev._tcp.local.",    # Eski iOS
            ]
            for stype in types:
                try:
                    ServiceBrowser(zc, stype, handlers=[on_service_state_change])
                except Exception:  # noqa: BLE001
                    continue
            time.sleep(6)  # iPhone cevabı için biraz daha bekle
            zc.close()
        except Exception as exc:  # noqa: BLE001
            if on_error:
                on_error(f"Zeroconf taraması atlandı: {exc}")
        return result
