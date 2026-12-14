import logging


response = {}

try:
    token = params.get("connect_authorization_token")
    if not token:
        token = kaspersky_lib.kaspersky_start_session(params, ssl_verify)
    if not token:
        response["error"] = "Unauthorized: KSC session token is unavailable."
    else:
        host_filters = kaspersky_lib.kaspersky_filters_for_endpoint(params)
        if not host_filters:
            response["error"] = "No IP address, hostname, or MAC address found to query for endpoint."
        else:
            hosts = []
            for host_filter in host_filters:
                hosts = kaspersky_lib.kaspersky_find_hosts(params, ssl_verify, token, host_filter, page_size=1)
                if hosts:
                    break
            if not hosts:
                response["error"] = "No Kaspersky Security Center host matched the endpoint."
            else:
                host = hosts[0]
                host_id = host.get("KLHST_WKS_HOSTNAME")
                if host_id:
                    try:
                        full_host = kaspersky_lib.kaspersky_get_host_info(params, ssl_verify, token, host_id)
                        if full_host:
                            host.update(full_host)
                    except Exception as err:
                        logging.debug("kaspersky GetHostInfo failed for %s: %s", host_id, err)
                    products = kaspersky_lib.kaspersky_get_host_products(params, ssl_verify, token, host_id)
                else:
                    products = {}
                response["properties"] = kaspersky_lib.kaspersky_host_to_properties(host, products)
                logging.debug("kaspersky resolved properties for host %s", host_id)
except Exception as e:
    response["error"] = "Could not resolve Kaspersky Security Center properties: {}".format(e)
    logging.debug("kaspersky resolve failed: %s", e)
