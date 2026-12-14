import logging


response = {}

try:
    token = params.get("connect_authorization_token")
    if not token:
        token = kaspersky_lib.kaspersky_start_session(params, ssl_verify)
    if not token:
        response["error"] = "Unauthorized: KSC session token is unavailable."
    else:
        host_filter = params.get("connect_kaspersky_host_filter") or kaspersky_lib.KSC_DEFAULT_FILTER
        start_page, end_page = kaspersky_lib.kaspersky_parse_page_range(params.get("connect_kaspersky_page_range"))
        page_size = int(params.get("connect_kaspersky_page_size") or 100)
        hosts = kaspersky_lib.kaspersky_find_hosts(params, ssl_verify, token, host_filter, start_page=start_page, end_page=end_page, page_size=page_size)
        endpoints = []
        for host in hosts:
            host_id = host.get("KLHST_WKS_HOSTNAME")
            products = kaspersky_lib.kaspersky_get_host_products(params, ssl_verify, token, host_id) if host_id else {}
            properties = kaspersky_lib.kaspersky_host_to_properties(host, products)
            endpoint = {"properties": properties}
            ip_address = properties.get("connect_kaspersky_ip_address")
            if ip_address:
                endpoint["ip"] = str(ip_address)
            if properties.get("connect_kaspersky_hostname"):
                endpoint["hostname"] = properties.get("connect_kaspersky_hostname")
            if endpoint.get("ip"):
                endpoints.append(endpoint)
        response["endpoints"] = endpoints
        logging.debug("kaspersky poll returned %s endpoints.", len(endpoints))
except Exception as e:
    response["error"] = "Could not poll Kaspersky Security Center endpoints: {}".format(e)
    logging.debug("kaspersky poll failed: %s", e)
