#!/bin/sh
# Generate the Mosquitto password file from environment variables so that no
# credentials are ever committed to the repository, then start the broker.
set -eu

: "${MQTT_USERNAME:?MQTT_USERNAME must be set}"
: "${MQTT_PASSWORD:?MQTT_PASSWORD must be set}"

rm -f /mosquitto/config/passwd
mosquitto_passwd -b -c /mosquitto/config/passwd "$MQTT_USERNAME" "$MQTT_PASSWORD"
# The broker drops privileges to the "mosquitto" user, which must be able to
# read the password file even when it was created by root.
chmod 644 /mosquitto/config/passwd
exec mosquitto -c /mosquitto/config/mosquitto.conf
