import base64
import calendar
import json
import logging
import socket
import struct
import time
import urllib.parse

import requests

from connectproxyserver import ConnectProxyServer, ProxyProtocol


KSC_APP_VERSION = "1.0.0"
KSC_DEFAULT_FILTER = ""
KSC_HOST_FIELDS = [
    "KLHST_WKS_HOSTNAME",
    "KLHST_WKS_DN",
    "KLHST_WKS_FQDN",
    "KLHST_WKS_WINHOSTNAME",
    "KLHST_WKS_DNSNAME",
    "KLHST_WKS_GROUPID",
    "grp_full_name",
    "KLHST_WKS_WINDOMAIN_TYPE",
    "KLHST_WKS_STATUS",
    "KLHST_WKS_STATUS_ID",
    "KLHST_WKS_STATUS_MASK",
    "KLHST_WKS_STATUS_HSDP",
    "KLHST_HSDP_REASONS_ALL",
    "KLHST_INSTANCEID",
    "KLHST_WKS_OS_NAME",
    "KLHST_WKS_IP",
    "KLHST_WKS_IP_LONG",
    "KLHST_WKS_CONNECT_IP_LONG",
    "KLHST_WKS_LAST_VISIBLE",
    "KLHST_WKS_LAST_UPDATE",
    "KLHST_WKS_LAST_NAGENT_CONNECTED",
    "KLHST_WKS_LAST_FULLSCAN",
    "KLHST_WKS_VIRUS_COUNT",
    "KLHST_WKS_UNCURED_COUNT",
    "KLHST_WKS_RTP_STATE",
    "KLHST_WKS_RTP_AV_VERSION",
    "KLHST_WKS_NAG_VERSION",
    "KLHST_WKS_RTP_AV_BASES_TIME",
    "KLHST_WKS_AV_BASES_DATE",
    "KLHST_WKS_AV_BASES_RECORDS",
    "KLHST_INACT_BASES_PRESENT",
    "KLHST_WKS_LIC_EXPIRATION",
    "KLHST_WKS_RBT_REQUIRED",
    "KLHST_WKS_RBT_REQUEST_REASON",
    "KLHST_WKS_RBT_REQUEST_TIME",
    "KLHST_WKS_OWNER_ID",
    "KLHST_APP_INFO",
    "KLHST_WKS_PRODUCT_NAME",
    "KLHST_WKS_PRODUCT_VERSION",
    "KLHST_WKS_PRODUCT_DISPLAY_VERSION"
]

RTP_STATE = {
    0: "Unknown",
    1: "Stopped",
    2: "Suspended",
    3: "Starting",
    4: "Running",
    5: "Running with errors",
    6: "Running and disabled by policy",
    7: "Running and suspended by user",
    8: "Running and suspended by license",
    9: "Failure",
    10: "Not installed",
    11: "Not supported by license"
}

KSC_ACTION_TASK_FIELDS = {
    "install_antivirus": "connect_kaspersky_install_antivirus_task",
    "update_database": "connect_kaspersky_update_database_task",
    "quick_scan": "connect_kaspersky_quick_scan_task",
    "full_scan": "connect_kaspersky_full_scan_task"
}

PRODUCT_NAME_BY_CODE_VERSION = {
    ("1093", "1.0.0.0"): "Kaspersky Administration Server",
    ("1103", "1.0.0.0"): "Kaspersky Network Agent",
    ("Workstation", "5.0.0.0"): "Kaspersky Anti-Virus 5.0 for Windows Workstation",
    ("Fileserver", "5.0.0.0"): "Kaspersky Anti-Virus 5.0 for Windows File Server",
    ("KAVWKS6", "6.0.0.0"): "Kaspersky Anti-Virus 6.0 for Windows Workstation",
    ("KAVFS6", "6.0.0.0"): "Kaspersky Anti-Virus 6.0 for Windows File Server",
    ("KAVWKS6", "6.0.4.0"): "Kaspersky Anti-Virus 6.0 for Windows Workstation MP1",
    ("KAVFS6", "6.0.4.0"): "Kaspersky Anti-Virus 6.0 for Windows File Server MP1",
    ("KAVFSEE", "6.0.0.0"): "Kaspersky Anti-Virus 6.0 for Windows Servers Enterprise Edition",
    ("KAVFSEE", "8.0.0.0"): "Kaspersky Anti-Virus 8.0 for Windows Servers Enterprise Edition",
    ("KLIN", "6.0.0.0"): "Kaspersky Anti-Virus 6.0 for Linux File Server",
    ("KES", "8.1.0.0"): "Kaspersky Enterprise Security 8.0",
    ("KES", "10.1.0.0"): "Kaspersky Enterprise Security 10.0",
    ("KES", "10.2.1.0"): "Kaspersky Endpoint Security 10 MR1",
    ("KES", "10.2.2.0"): "Kaspersky Endpoint Security 10 SP1",
    ("KES", "10.2.4.0"): "Kaspersky Endpoint Security 10 SP1 MR1",
    ("KES", "11.0.0.0"): "Kaspersky Endpoint Security 11",
    ("KSVLA", "3.0.0.0"): "Kaspersky Security for Virtualization Light Agent 3.0"
}

PRODUCT_NAME_BY_CODE = {
    "1093": "Kaspersky Administration Server",
    "1103": "Kaspersky Network Agent",
    "Workstation": "Kaspersky Anti-Virus for Windows Workstation",
    "Fileserver": "Kaspersky Anti-Virus for Windows File Server",
    "KAVWKS6": "Kaspersky Anti-Virus 6.0 for Windows Workstation",
    "KAVFS6": "Kaspersky Anti-Virus 6.0 for Windows File Server",
    "KAVFSEE": "Kaspersky Anti-Virus for Windows Servers Enterprise Edition",
    "KLIN": "Kaspersky Anti-Virus for Linux File Server",
    "KES": "Kaspersky Endpoint Security",
    "KSVLA": "Kaspersky Security for Virtualization Light Agent"
}


def kaspersky_base_url(params):
    server = str(params.get("connect_kaspersky_server", "")).strip()
    port = str(params.get("connect_kaspersky_port", "13299")).strip()
    if not server:
        raise ValueError("KSC server address is empty.")
    if server.startswith("http://") or server.startswith("https://"):
        parsed = urllib.parse.urlparse(server)
        if parsed.port or not port:
            return server.rstrip("/")
        return "{}://{}:{}".format(parsed.scheme, parsed.hostname, port).rstrip("/")
    return "https://{}:{}".format(server, port).rstrip("/")


def kaspersky_timeout(params):
    return max(1, int(params.get("connect_kaspersky_timeout") or 10))


def kaspersky_retries(params):
    return max(0, int(params.get("connect_kaspersky_retries") or 3))


def kaspersky_b64(value):
    return base64.b64encode(str(value or "").encode("utf-8")).decode("ascii")


def kaspersky_basic_header(params):
    username = params.get("connect_kaspersky_username")
    password = params.get("connect_kaspersky_password")
    domain = params.get("connect_kaspersky_domain")
    internal = params.get("connect_kaspersky_internal_user")
    internal_flag = "1" if str(internal).lower() in ("true", "1", "yes") else "0"
    parts = [
        'user="{}"'.format(kaspersky_b64(username)),
        'pass="{}"'.format(kaspersky_b64(password)),
        'internal="{}"'.format(internal_flag)
    ]
    if domain and internal_flag == "0":
        parts.append('domain="{}"'.format(kaspersky_b64(domain)))
    return "KSCBasic " + ", ".join(parts)


def kaspersky_headers(params, token=None, auth=False):
    headers = {
        "Content-Type": "application/json"
    }
    if auth:
        headers["Authorization"] = kaspersky_basic_header(params)
    if token:
        headers["X-KSC-Session"] = token
    vserver = params.get("connect_kaspersky_virtual_server")
    if vserver:
        headers["X-KSC-VServer"] = kaspersky_b64(vserver)
    return headers


def kaspersky_effective_ssl_verify(params, ssl_verify_value):
    verify_config = str(params.get("connect_kaspersky_verify_certificate", "false")).lower()
    if verify_config in ("true", "1", "yes"):
        return ssl_verify_value
    return False


def kaspersky_call(params, ssl_verify_value, method, body=None, token=None, auth=False):
    url = "{}/api/v1.0/{}".format(kaspersky_base_url(params), method)
    payload = body if body is not None else {}
    headers = kaspersky_headers(params, token=token, auth=auth)
    verify_value = kaspersky_effective_ssl_verify(params, ssl_verify_value)
    last_error = None
    for attempt in range(kaspersky_retries(params) + 1):
        try:
            logging.debug("kaspersky %s calling %s attempt %s with payload keys %s", KSC_APP_VERSION, method, attempt + 1, list(payload.keys()))
            proxy_server = ConnectProxyServer(params)
            with proxy_server.get_requests_session(ProxyProtocol.all, headers=headers, verify=verify_value) as session:
                session.verify = verify_value
                resp = session.post(
                    url,
                    json=payload,
                    proxies=proxy_server.proxies,
                    timeout=kaspersky_timeout(params),
                    verify=verify_value
                )
            data = resp.text or ""
            if resp.status_code >= 400:
                detail = resp.headers.get("X-KSC-ErrorMsg") or data or resp.reason
                last_error = "HTTP {} calling {}: {}. App version {} payload keys {}.".format(resp.status_code, method, detail, KSC_APP_VERSION, list(payload.keys()))
                if resp.status_code in (400, 401, 403, 404, 405):
                    break
                raise RuntimeError(last_error)
            result = resp.json() if data else {}
            if result.get("PxgError"):
                raise RuntimeError(kaspersky_error_message(result.get("PxgError")))
            return result
        except requests.exceptions.RequestException as err:
            last_error = "Request error calling {}: {}. App version {} payload keys {}.".format(method, err, KSC_APP_VERSION, list(payload.keys()))
        except ValueError as err:
            last_error = "Invalid JSON response calling {}: {}. App version {} payload keys {}.".format(method, err, KSC_APP_VERSION, list(payload.keys()))
        except Exception as err:
            last_error = "Error calling {}: {}. App version {} payload keys {}.".format(method, err, KSC_APP_VERSION, list(payload.keys()))
        if attempt < kaspersky_retries(params):
            time.sleep(min(2 ** attempt, 10))
    raise RuntimeError(last_error or "Unknown KSC API error.")


def kaspersky_error_message(error_obj):
    if isinstance(error_obj, dict):
        return error_obj.get("message") or error_obj.get("format") or json.dumps(error_obj)
    return str(error_obj)


def kaspersky_start_session(params, ssl_verify_value):
    result = kaspersky_call(params, ssl_verify_value, "Session.StartSession", {}, auth=True)
    token = result.get("PxgRetVal")
    if not token:
        raise RuntimeError("KSC did not return a session token.")
    return token


def kaspersky_is_invalid_session(error):
    message = str(error or "").lower()
    return "invalid session" in message or "http 401" in message or "unauthorized" in message


def kaspersky_ping(params, ssl_verify_value, token):
    kaspersky_call(params, ssl_verify_value, "Session.Ping", {}, token=token)
    return True


def kaspersky_find_hosts(params, ssl_verify_value, token, filter_text, fields=None, start_page=1, end_page=None, page_size=None):
    fields = fields or KSC_HOST_FIELDS
    page_size = max(1, int(page_size or params.get("connect_kaspersky_page_size") or 100))
    result = kaspersky_call(params, ssl_verify_value, "HostGroup.FindHosts", {
        "wstrFilter": filter_text if filter_text is not None else KSC_DEFAULT_FILTER,
        "vecFieldsToReturn": fields,
        "vecFieldsToOrder": [],
        "lMaxLifeTime": 1200
    }, token=token)
    accessor = result.get("strAccessor")
    raw_count = result.get("PxgRetVal")
    if raw_count is None:
        raw_count = result.get("RetVal")
    count = int(raw_count or 0)
    if accessor and count <= 0:
        try:
            count_result = kaspersky_call(params, ssl_verify_value, "ChunkAccessor.GetItemsCount", {
                "strAccessor": accessor
            }, token=token)
            count = int(count_result.get("PxgRetVal") or count_result.get("RetVal") or 0)
        except Exception as err:
            logging.debug("kaspersky GetItemsCount failed for accessor %s: %s", accessor, err)
    hosts = []
    if not accessor or count <= 0:
        return hosts
    try:
        n_start = max(0, (int(start_page or 1) - 1) * page_size)
        n_end_limit = count if not end_page else min(count, int(end_page) * page_size)
        while n_start < n_end_limit:
            n_count = min(page_size, n_end_limit - n_start)
            chunk = kaspersky_call(params, ssl_verify_value, "ChunkAccessor.GetItemsChunk", {
                "strAccessor": accessor,
                "nStart": n_start,
                "nCount": n_count
            }, token=token)
            pchunk = kaspersky_unwrap(chunk.get("pChunk") or {})
            for host in pchunk.get("KLCSP_ITERATOR_ARRAY") or []:
                hosts.append(kaspersky_unwrap(host))
            n_start += n_count
    finally:
        try:
            kaspersky_call(params, ssl_verify_value, "ChunkAccessor.Release", {"strAccessor": accessor}, token=token)
        except Exception as err:
            logging.debug("kaspersky failed to release host accessor: %s", err)
    return hosts


def kaspersky_get_host_info(params, ssl_verify_value, token, host_id):
    result = kaspersky_call(params, ssl_verify_value, "HostGroup.GetHostInfo", {
        "strHostName": host_id,
        "pFields2Return": KSC_HOST_FIELDS
    }, token=token)
    return kaspersky_unwrap(result.get("PxgRetVal") or {})


def kaspersky_get_host_products(params, ssl_verify_value, token, host_id):
    try:
        result = kaspersky_call(params, ssl_verify_value, "HostGroup.GetHostProducts", {"strHostName": host_id}, token=token)
        return kaspersky_unwrap(result.get("PxgRetVal") or {})
    except Exception as err:
        logging.debug("kaspersky GetHostProducts failed for %s: %s", host_id, err)
        return {}


def kaspersky_parse_page_range(page_range):
    if not page_range:
        return 1, None
    cleaned = str(page_range).strip()
    if "-" not in cleaned:
        page = int(cleaned)
        return page, page
    parts = [p.strip() for p in cleaned.split("-") if p.strip()]
    if len(parts) != 2:
        return 1, None
    start_page = max(1, int(parts[0]))
    end_page = max(start_page, int(parts[1]))
    return start_page, end_page


def kaspersky_escape_filter_value(value):
    return str(value).replace('"', '""')


def kaspersky_filters_for_endpoint(params):
    ip = params.get("ip")
    hostname = params.get("hostname") or params.get("host_name") or params.get("nbthost") or params.get("dns_name")
    mac = params.get("mac")
    filters = []
    if ip:
        ip_int = kaspersky_ip_to_int(ip)
        if ip_int is not None:
            filters.append("(KLHST_WKS_IP={})".format(ip_int))
    if hostname:
        escaped = kaspersky_escape_filter_value(hostname)
        filters.append('(KLHST_WKS_FQDN="{}")'.format(escaped))
        filters.append('(KLHST_WKS_DN="{}")'.format(escaped))
        filters.append('(KLHST_WKS_WINHOSTNAME="{}")'.format(escaped))
        filters.append('(KLHST_WKS_DNSNAME="{}")'.format(escaped))
        if "." in escaped:
            short_name = escaped.split(".", 1)[0]
            filters.append('(KLHST_WKS_DN="{}")'.format(short_name))
            filters.append('(KLHST_WKS_WINHOSTNAME="{}")'.format(short_name))
            filters.append('(KLHST_WKS_DNSNAME="{}")'.format(short_name))
    if mac:
        logging.debug("kaspersky received MAC %s, but KSC host search matching is performed by IP then hostname.", mac)
    return filters


def kaspersky_to_epoch(value):
    value = kaspersky_unwrap(value)
    if not value:
        return None
    if isinstance(value, (int, float)):
        return int(value)
    if isinstance(value, dict):
        value = value.get("value")
    if not value:
        return None
    try:
        clean = str(value).replace("Z", "+00:00")
        return int(calendar.timegm(time.strptime(clean[:19], "%Y-%m-%dT%H:%M:%S")))
    except Exception:
        try:
            return int(calendar.timegm(time.strptime(str(value)[:19], "%Y-%m-%d %H:%M:%S")))
        except Exception:
            return None


def kaspersky_unwrap(value):
    if isinstance(value, dict):
        if "type" in value and "value" in value and len(value) <= 2:
            return kaspersky_unwrap(value.get("value"))
        return dict((k, kaspersky_unwrap(v)) for k, v in value.items())
    if isinstance(value, list):
        return [kaspersky_unwrap(item) for item in value]
    return value


def kaspersky_safe_int(value, default=0):
    value = kaspersky_unwrap(value)
    if value is None or value == "":
        return default
    try:
        return int(value)
    except Exception:
        return default


def kaspersky_ip_to_int(value):
    try:
        return struct.unpack("!I", socket.inet_aton(str(value)))[0]
    except Exception:
        return None


def kaspersky_ip_from_int(value):
    if value is None:
        return ""
    if isinstance(value, dict):
        value = value.get("value")
    try:
        return socket.inet_ntoa(struct.pack("!I", int(value) & 0xFFFFFFFF))
    except Exception:
        return ""


def kaspersky_ip_from_little_endian_int(value):
    if value is None:
        return ""
    if isinstance(value, dict):
        value = value.get("value")
    try:
        return socket.inet_ntoa(struct.pack("<I", int(value) & 0xFFFFFFFF))
    except Exception:
        return ""


def kaspersky_ip_from_ksc_int(value):
    network = kaspersky_ip_from_int(value)
    little = kaspersky_ip_from_little_endian_int(value)
    for candidate in (little, network):
        if candidate.startswith("10.") or candidate.startswith("192.168.") or candidate.startswith("127."):
            return candidate
        if candidate.startswith("172."):
            try:
                second_octet = int(candidate.split(".")[1])
                if 16 <= second_octet <= 31:
                    return candidate
            except Exception:
                pass
    return little or network


def kaspersky_bool_from_status_bit(status, bit):
    try:
        return bool(int(status) & (1 << bit))
    except Exception:
        return False


def kaspersky_device_status(status_id, status_mask):
    try:
        sid = int(status_id)
        smask = int(status_mask or 0)
        if sid == 0 and smask == 0:
            return "ok"
        if sid in (1, 2) or smask:
            return "warning"
        return "critical"
    except Exception:
        return "unknown"


def kaspersky_license_status(expiration_epoch):
    if not expiration_epoch:
        return "unknown"
    return "expired" if expiration_epoch < int(time.time()) else "valid"


def kaspersky_task_id(task):
    if not isinstance(task, dict):
        return ""
    ids = kaspersky_task_ids(task)
    return ids[0] if ids else ""


def kaspersky_task_ids(task):
    if not isinstance(task, dict):
        return []
    ids = []
    for key in ("TASK_UNIQUE_ID", "KLTSK_TASKID", "KLTSK_ID", "KLTSK_TASK_ID", "strTask", "strTaskId", "id", "TaskID", "TaskId", "TASKID", "nTaskId"):
        value = task.get(key)
        if value:
            task_id = str(kaspersky_unwrap(value))
            if task_id and task_id not in ids:
                ids.append(task_id)
    return ids


def kaspersky_task_name(task):
    if not isinstance(task, dict):
        return ""
    info = kaspersky_unwrap(task.get("TASK_INFO_PARAMS") or {})
    if isinstance(info, dict) and info.get("DisplayName"):
        return str(info.get("DisplayName"))
    for key in ("TASK_NAME", "DisplayName", "name", "KLTSK_DN", "KLTSK_NAME", "TASK_DISPLAY_NAME"):
        value = task.get(key)
        if value:
            return str(kaspersky_unwrap(value))
    return kaspersky_task_id(task)


def kaspersky_task_from_id(params, ssl_verify_value, token, task_id):
    result = kaspersky_unwrap(kaspersky_call(params, ssl_verify_value, "Tasks.GetTask", {"strTask": str(task_id)}, token=token))
    task = result.get("pTaskData") or result.get("PxgRetVal") or result
    if not isinstance(task, dict):
        task = {}
    task = kaspersky_unwrap(task)
    task_ids = kaspersky_task_ids(task)
    task_id_text = str(task_id)
    if task_id_text and task_id_text not in task_ids:
        task_ids.insert(0, task_id_text)
    task_name = kaspersky_task_name(task) or task_id_text
    return {"id": task_ids[0] if task_ids else task_id_text, "ids": task_ids or [task_id_text], "name": task_name}


def kaspersky_host_name_candidates(params):
    candidates = []
    for key in ("connect_kaspersky_hostname", "connect_kaspersky_fqdn", "connect_kaspersky_host_id", "hostname", "host_name", "nbthost", "dns_name"):
        value = str(params.get(key) or "").strip()
        if value and value not in candidates:
            candidates.append(value)
        if "." in value:
            short_value = value.split(".", 1)[0]
            if short_value and short_value not in candidates:
                candidates.append(short_value)
    return candidates


def kaspersky_domain_candidates(params):
    candidates = [""]
    for key in ("connect_kaspersky_domain", "domain"):
        value = str(params.get(key) or "").strip()
        if value and value not in candidates:
            candidates.append(value)
    fqdn = str(params.get("connect_kaspersky_fqdn") or params.get("hostname") or "").strip()
    if "." in fqdn:
        domain = fqdn.split(".", 1)[1]
        if domain and domain not in candidates:
            candidates.append(domain)
    return candidates


def kaspersky_host_task_lookup(params, ssl_verify_value, token):
    task_lookup = {}
    for host_name in kaspersky_host_name_candidates(params):
        for domain_name in kaspersky_domain_candidates(params):
            try:
                result = kaspersky_unwrap(kaspersky_call(params, ssl_verify_value, "Tasks.GetAllTasksOfHost", {
                    "strDomainName": domain_name,
                    "strHostName": host_name
                }, token=token))
            except Exception as err:
                logging.debug("kaspersky GetAllTasksOfHost failed for domain '%s' host '%s': %s", domain_name, host_name, err)
                continue
            task_ids = result.get("PxgRetVal") if isinstance(result, dict) else result
            if not isinstance(task_ids, list):
                continue
            for task_id in task_ids:
                try:
                    task = kaspersky_task_from_id(params, ssl_verify_value, token, task_id)
                except Exception as err:
                    logging.debug("kaspersky GetTask failed for host task id %s: %s", task_id, err)
                    task = {"id": str(task_id), "ids": [str(task_id)], "name": str(task_id)}
                for candidate_id in task.get("ids") or [task.get("id")]:
                    if candidate_id:
                        task_lookup[str(candidate_id)] = task
                if task.get("name"):
                    task_lookup[task.get("name")] = task
    return task_lookup


def kaspersky_task_id_from_text(value):
    text = str(value or "")
    marker = "Task ID:"
    if marker not in text:
        return ""
    tail = text.split(marker, 1)[1].strip()
    for separator in ("|", "\n", "\r"):
        if separator in tail:
            tail = tail.split(separator, 1)[0].strip()
    if tail.lower() == "unknown":
        return ""
    return tail


def kaspersky_first_product(products, host):
    product_code = str(host.get("KLHST_WKS_PRODUCT_NAME") or "")
    product_version = str(host.get("KLHST_WKS_PRODUCT_VERSION") or host.get("KLHST_WKS_PRODUCT_DISPLAY_VERSION") or "")
    product_display_version = str(host.get("KLHST_WKS_PRODUCT_DISPLAY_VERSION") or "")
    product_name = kaspersky_product_display_name(product_code, product_version, product_display_version)
    database_version = str(host.get("KLHST_WKS_AV_BASES_RECORDS") or "")
    if isinstance(products, dict):
        for pname, versions in products.items():
            if not product_name:
                product_name = str(pname)
            if isinstance(versions, dict):
                for version, pdata in versions.items():
                    if not product_version:
                        product_version = str(version)
                    if isinstance(pdata, dict) and not database_version:
                        database_version = str(pdata.get("BaseRecords") or "")
                    return product_name, product_version, database_version
    return product_name, product_version, database_version


def kaspersky_product_display_name(product_code, product_version, display_version=""):
    code = str(product_code or "")
    version = str(product_version or "")
    if not code:
        return ""
    if code == "KES" and version == "11.0.0.0" and str(display_version).startswith("12"):
        return "Kaspersky Endpoint Security 12"
    return PRODUCT_NAME_BY_CODE_VERSION.get((code, version)) or PRODUCT_NAME_BY_CODE.get(code) or code


def kaspersky_is_av_product(product_code, product_name):
    code = str(product_code or "").lower()
    name = str(product_name or "").lower()
    if code in ("1093", "1103") or "administration server" in name or "network agent" in name:
        return False
    av_tokens = (
        "kes",
        "kav",
        "anti-virus",
        "antivirus",
        "endpoint security",
        "enterprise security",
        "security for virtualization",
        "workstation",
        "fileserver",
        "file server"
    )
    return any(token in code or token in name for token in av_tokens)


def kaspersky_host_to_properties(host, products=None):
    status = host.get("KLHST_WKS_STATUS")
    rtp_state = kaspersky_safe_int(host.get("KLHST_WKS_RTP_STATE"), 0)
    host_id = host.get("KLHST_WKS_HOSTNAME")
    host_id = host_id.strip() if isinstance(host_id, str) else None
    ip_address = host.get("KLHST_WKS_IP")
    if isinstance(ip_address, int):
        ip_address = kaspersky_ip_from_ksc_int(ip_address)
    if not ip_address:
        ip_address = kaspersky_ip_from_little_endian_int(host.get("KLHST_WKS_IP_LONG") or host.get("KLHST_WKS_CONNECT_IP_LONG"))
    license_expiration = kaspersky_to_epoch(host.get("KLHST_WKS_LIC_EXPIRATION"))
    product_name, product_version, database_version = kaspersky_first_product(products or {}, host)
    product_code = str(host.get("KLHST_WKS_PRODUCT_NAME") or "")
    av_version = host.get("KLHST_WKS_RTP_AV_VERSION") or ""
    av_installed = bool(av_version) or rtp_state not in (0, 10, 11) or kaspersky_is_av_product(product_code, product_name)
    av_running = rtp_state == 4
    threat_count = kaspersky_safe_int(host.get("KLHST_WKS_VIRUS_COUNT"), 0)
    # Leave missing counts unresolved instead of reporting zero.
    uncured_count = kaspersky_safe_int(host.get("KLHST_WKS_UNCURED_COUNT"), None)
    if uncured_count is not None and uncured_count < 0:
        uncured_count = None
    reboot_required = bool(host.get("KLHST_WKS_RBT_REQUIRED"))
    properties = {
        "connect_kaspersky_host_id": host_id or None,
        "connect_kaspersky_hostname": host.get("KLHST_WKS_DN") or host.get("KLHST_WKS_WINHOSTNAME") or host.get("KLHST_WKS_DNSNAME") or "",
        "connect_kaspersky_fqdn": host.get("KLHST_WKS_FQDN") or "",
        "connect_kaspersky_ip_address": ip_address or "",
        "connect_kaspersky_os": host.get("KLHST_WKS_OS_NAME") or "",
        "connect_kaspersky_logged_in_user": str(host.get("KLHST_WKS_OWNER_ID") or ""),
        "connect_kaspersky_group_id": kaspersky_safe_int(host.get("KLHST_WKS_GROUPID"), 0),
        "connect_kaspersky_group_full_name": host.get("grp_full_name") or "",
        "connect_kaspersky_windows_domain_type": kaspersky_safe_int(host.get("KLHST_WKS_WINDOMAIN_TYPE"), 0),
        "connect_kaspersky_network_agent_installed": kaspersky_bool_from_status_bit(status, 2) or bool(host.get("KLHST_INSTANCEID")),
        "connect_kaspersky_network_agent_running": kaspersky_bool_from_status_bit(status, 3),
        "connect_kaspersky_network_agent_version": host.get("KLHST_WKS_NAG_VERSION") or "",
        "connect_kaspersky_av_installed": av_installed,
        "connect_kaspersky_av_running": av_running,
        "connect_kaspersky_realtime_protection_status": str(rtp_state),
        "connect_kaspersky_antivirus_version": av_version,
        "connect_kaspersky_last_connection_time": kaspersky_to_epoch(host.get("KLHST_WKS_LAST_NAGENT_CONNECTED") or host.get("KLHST_WKS_LAST_VISIBLE")),
        "connect_kaspersky_last_antivirus_update_date": kaspersky_to_epoch(host.get("KLHST_WKS_LAST_UPDATE")),
        "connect_kaspersky_database_release_date": kaspersky_to_epoch(host.get("KLHST_WKS_RTP_AV_BASES_TIME") or host.get("KLHST_WKS_AV_BASES_DATE")),
        "connect_kaspersky_last_full_scan": kaspersky_to_epoch(host.get("KLHST_WKS_LAST_FULLSCAN")),
        "connect_kaspersky_threat_count": threat_count,
        "connect_kaspersky_uncured_count": uncured_count,
        "connect_kaspersky_device_status": kaspersky_device_status(host.get("KLHST_WKS_STATUS_ID"), host.get("KLHST_WKS_STATUS_MASK")),
        "connect_kaspersky_license_status": kaspersky_license_status(license_expiration),
        "connect_kaspersky_license_expiration": license_expiration,
        "connect_kaspersky_reboot_required": reboot_required,
        "connect_kaspersky_reboot_request_reason": str(host.get("KLHST_WKS_RBT_REQUEST_REASON") or ""),
        "connect_kaspersky_reboot_request_time": kaspersky_to_epoch(host.get("KLHST_WKS_RBT_REQUEST_TIME")),
        "connect_kaspersky_product_name": product_name,
        "connect_kaspersky_product_version": product_version
    }
    return {k: v for k, v in properties.items() if v is not None}


def kaspersky_task_iterator_filters(params, task_name=None):
    filters = []
    seen = set()
    group_candidates = [(0, False), (0, True)]
    endpoint_group = kaspersky_safe_int(params.get("connect_kaspersky_group_id"), None)
    if endpoint_group is not None and endpoint_group not in (0,):
        group_candidates.append((endpoint_group, True))
    for group_id, group_significant in group_candidates:
        filter_body = {
            "nGroupId": group_id,
            "bGroupIdSignificant": group_significant,
            "strProductName": None,
            "strVersion": None,
            "strComponentName": None,
            "strInstanceId": None,
            "strTaskName": task_name,
            "bIncludeSupergroups": True
        }
        key = (group_id, group_significant, task_name or "")
        if key not in seen:
            filters.append(filter_body)
            seen.add(key)
    return filters


def kaspersky_task_lookup(params, ssl_verify_value, token, task_name=None):
    task_lookup = {}
    seen_task_ids = set()
    for filter_body in kaspersky_task_iterator_filters(params, task_name=task_name):
        try:
            result = kaspersky_call(params, ssl_verify_value, "Tasks.ResetTasksIterator", filter_body, token=token)
        except Exception as err:
            logging.debug("kaspersky failed to reset task iterator with filter %s: %s", filter_body, err)
            continue
        result = kaspersky_unwrap(result)
        iterator = result.get("strTaskIteratorId") or result.get("strIteratorId") or result.get("PxgRetVal")
        if not iterator:
            continue
        try:
            while True:
                try:
                    item = kaspersky_call(params, ssl_verify_value, "Tasks.GetNextTask", {"strTaskIteratorId": iterator}, token=token)
                except Exception:
                    break
                item = kaspersky_unwrap(item)
                task = item.get("pTaskData") or item.get("PxgRetVal") or item.get("pTask") or item.get("task") or {}
                if not task:
                    break
                task = kaspersky_unwrap(task)
                task_ids = kaspersky_task_ids(task)
                task_id = task_ids[0] if task_ids else ""
                if task_id and task_id in seen_task_ids:
                    continue
                if task_id:
                    seen_task_ids.add(task_id)
                display_name = kaspersky_task_name(task)
                task_obj = {"id": task_id, "ids": task_ids, "name": display_name}
                for candidate_id in task_ids:
                    task_lookup[candidate_id] = task_obj
                if display_name:
                    task_lookup[display_name] = task_obj
        finally:
            try:
                kaspersky_call(params, ssl_verify_value, "Tasks.ReleaseTasksIterator", {"strTaskIteratorId": iterator}, token=token)
            except Exception as err:
                logging.debug("kaspersky failed to release task iterator: %s", err)
    return task_lookup


def kaspersky_find_task_by_action(params, ssl_verify_value, token, action_key):
    field_name = KSC_ACTION_TASK_FIELDS.get(action_key)
    action_param_name = "{}_value".format(field_name)
    configured_task = str(params.get(field_name) or params.get(action_param_name) or params.get("kaspersky_task") or "").strip()
    if not configured_task:
        raise RuntimeError("No KSC task is configured for action '{}'. Set {} in the app configuration or action parameter to the KSC task ID or exact task name.".format(action_key, field_name))
    parsed_task_id = kaspersky_task_id_from_text(configured_task)
    lookup_value = parsed_task_id or configured_task
    if lookup_value.isdigit():
        return {"id": lookup_value, "ids": [lookup_value], "name": lookup_value}
    # A display name may be visible only in the full or host-specific task list.
    tasks = kaspersky_task_lookup(params, ssl_verify_value, token, task_name=lookup_value)
    tasks.update(kaspersky_task_lookup(params, ssl_verify_value, token))
    tasks.update(kaspersky_host_task_lookup(params, ssl_verify_value, token))
    direct = tasks.get(lookup_value)
    if isinstance(direct, dict) and direct.get("id"):
        return direct
    exact_name_matches = []
    seen = set()
    for task in tasks.values():
        if not isinstance(task, dict):
            continue
        task_id = task.get("id") or ""
        task_name = task.get("name") or ""
        if not task_id or task_id in seen:
            continue
        if task_id == lookup_value:
            return task
        if task_name.lower() == lookup_value.lower():
            exact_name_matches.append(task)
            seen.add(task_id)
    if len(exact_name_matches) == 1:
        return exact_name_matches[0]
    if len(exact_name_matches) > 1:
        raise RuntimeError("Multiple KSC tasks have the exact name '{}'. Configure {} with the task ID instead.".format(lookup_value, field_name))
    raise RuntimeError("KSC task '{}' was not found by exact name. Configure {} with the numeric KSC task ID, or verify the exact task display name.".format(lookup_value, field_name))


def kaspersky_run_action_task(params, ssl_verify_value, action_key):
    token = params.get("connect_authorization_token") or kaspersky_start_session(params, ssl_verify_value)
    task = kaspersky_find_task_by_action(params, ssl_verify_value, token, action_key)
    task_id = task.get("id")
    task_ids = task.get("ids") if isinstance(task.get("ids"), list) else []
    if task_id and task_id not in task_ids:
        task_ids.insert(0, task_id)
    if not task_ids:
        task_ids = [task_id]
    host_id = params.get("connect_kaspersky_host_id") or ""
    last_error = None
    selected_task_id = task_ids[0]
    for candidate_task_id in task_ids:
        selected_task_id = candidate_task_id
        if host_id:
            try:
                kaspersky_call(params, ssl_verify_value, "Tasks.AddHostToTask", {"strTask": candidate_task_id, "strHostName": host_id}, token=token)
            except Exception as err:
                logging.debug("kaspersky could not add host %s to task %s before run: %s", host_id, candidate_task_id, err)
        try:
            kaspersky_call(params, ssl_verify_value, "Tasks.RunTask", {"strTask": candidate_task_id}, token=token)
            break
        except Exception as err:
            if kaspersky_is_invalid_session(err):
                token = kaspersky_start_session(params, ssl_verify_value)
                try:
                    kaspersky_call(params, ssl_verify_value, "Tasks.RunTask", {"strTask": candidate_task_id}, token=token)
                    break
                except Exception as retry_err:
                    last_error = retry_err
            else:
                last_error = err
            logging.debug("kaspersky failed to run task id candidate %s for %s: %s", candidate_task_id, task.get("name"), last_error)
    else:
        raise RuntimeError("Could not run KSC task '{}' using task id candidates {}: {}".format(task.get("name") or task_id, task_ids, last_error))
    # RunTask confirms submission, not completion on the endpoint.
    return {"succeeded": True, "task_id": selected_task_id, "state": "Submitted"}






