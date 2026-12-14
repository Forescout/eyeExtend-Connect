import logging


response = {}

try:
    token = kaspersky_lib.kaspersky_start_session(params, ssl_verify)
    kaspersky_lib.kaspersky_ping(params, ssl_verify, token)
    response["succeeded"] = True
    response["result_msg"] = "Successfully connected to Kaspersky Security Center."
    logging.debug("kaspersky test succeeded.")
except Exception as e:
    response["succeeded"] = False
    response["result_msg"] = "Could not connect to Kaspersky Security Center: {}".format(e)
    logging.debug("kaspersky test failed: %s", e)
