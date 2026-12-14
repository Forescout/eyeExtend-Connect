import logging


response = {"token": ""}

try:
    token = kaspersky_lib.kaspersky_start_session(params, ssl_verify)
    response["token"] = token
    logging.debug("kaspersky authorization succeeded.")
except Exception as e:
    response["token"] = ""
    response["error"] = "Could not authorize to Kaspersky Security Center: {}".format(e)
    logging.debug("kaspersky authorization failed: %s", e)
