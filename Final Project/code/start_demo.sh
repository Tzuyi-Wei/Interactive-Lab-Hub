#!/bin/bash
# Start the whole flower demo from the Mac:
#   Pi (flower_osc.py: petals + light + proximity sensor)
#   -> flower_brain.py (microphone, Whisper speech-to-text, Ollama emotion, runs the flow)
#   -> TouchDesigner (lines + particles, words, music)
#   Pi USB camera (pi_camera.py): someone within ~1 m -> the flower greets; hands -> particles in bloom
#   (EYE=mac ./start_demo.sh uses the Mac camera for the hands instead, and only the Pi sensor)
#
#   (MIC=mac ./start_demo.sh listens with the Mac microphone instead of the Pi's USB one)
#   (PI_HOST=10.56.1.2 ./start_demo.sh: reach the Pi by its IP address, e.g. on RedRover where
#    alison.local is not found; the Pi's little screen or `hostname -I` shows the address)
#
# Before running:
#   - TouchDesigner is open with td_setup_music.py and td_setup_emotion.py run, timeline playing
#   - the Pi is on: Pi's own 27W plug first, wait 30 s, then the pHAT plug
#   - the Mac is on the same Wi-Fi as the Pi
# Run:   cd "Final Project/code" && ./start_demo.sh
#        ./start_demo.sh calibrate   only the Pi's petals + light, for lining up the projection
#                                    (td_setup_mapping.py: Calibrate + Movepetals move the petals)
# Stop:  Ctrl+C  (petals close, lights off, camera off)
# Logs:  /tmp/flower_pi.log  /tmp/flower_eye.log (Pi camera)  /tmp/flower_hands.log (Mac camera)

cd "$(dirname "$0")" || exit 1
PI_REDROVER=10.56.130.31    # the Pi's address on RedRover (alison.local is not found there; it may change)
if [ -z "$PI_HOST" ]; then
    PI_HOST=alison.local
    ping -c 1 -t 3 alison.local > /dev/null 2>&1 || PI_HOST=$PI_REDROVER
fi
PI="-o HostKeyAlias=alison.local pi@$PI_HOST"   # (by IP too: it must be the Pi we know)
PY=../mac-venv/bin/python
PI_CODE='~/flower/code'
EYE=${EYE:-pi}

echo "== checking"
if ! curl -s -m 2 http://127.0.0.1:11434/api/tags > /dev/null; then
    echo "starting Ollama (emotion model)"
    (ollama serve > /tmp/flower_ollama.log 2>&1 &)
    sleep 3
fi
if ! ssh -o ConnectTimeout=6 -o BatchMode=yes $PI true 2> /dev/null; then
    echo "cannot reach the Pi ($PI_HOST): is it on, and is the Mac on the same Wi-Fi?"
    exit 1
fi
# old copies: ask nicely (petals close, light off), then make sure they are gone - an old copy
# started in the background may ignore Ctrl+C and would keep the port busy
# ([f]lower_osc: the pattern must not match this ssh command itself)
ssh $PI 'pkill -INT -f "[f]lower_osc.py"; pkill -INT -f "[p]i_camera.py"; sleep 2;
         pkill -TERM -f "[f]lower_osc.py"; pkill -TERM -f "[p]i_camera.py"; sleep 1' 2> /dev/null

# the servo must know where the petals really are, or its first move jumps (20 kg servo)
echo
read -r -p "Where are the petals right now?  [c] closed  [o] open  > " where
case "$where" in
    c|C) angle=-40 ;;
    o|O) angle=20 ;;   # = "open" in the Pi's flower_calib.json
    *) echo "type c or o - stopping, nothing moved"; exit 1 ;;
esac
ssh $PI "cd $PI_CODE && echo '{\"angle\": $angle}' > flower_state.json && sync" || exit 1

cleanup() {
    echo
    echo "== stopping"
    [ -n "$HANDS" ] && kill -TERM "$HANDS" 2> /dev/null
    ssh $PI 'pkill -INT -f "[p]i_camera.py"' 2> /dev/null
    ssh $PI 'pkill -INT -f "[f]lower_osc.py"' 2> /dev/null    # it closes the petals and turns the light off
    sleep 2
    [ -n "$PI_JOB" ] && kill "$PI_JOB" 2> /dev/null
    [ -n "$EYE_JOB" ] && kill "$EYE_JOB" 2> /dev/null
    ssh $PI "sync" 2> /dev/null
    echo "stopped. The Pi stays on - before unplugging it: ssh pi@$PI_HOST 'sudo shutdown -h now'"
}
trap cleanup EXIT

echo "== starting the flower on the Pi"
ssh $PI "cd $PI_CODE && exec ../.venv/bin/python -u flower_osc.py" > /tmp/flower_pi.log 2>&1 &
PI_JOB=$!
sleep 3
if ! grep -q "listening for OSC" /tmp/flower_pi.log; then
    echo "the Pi side did not start:"; cat /tmp/flower_pi.log; exit 1
fi
grep "presence sensor" /tmp/flower_pi.log || echo "(no proximity sensor - press Enter to pretend someone came close)"

if [ "$1" = calibrate ]; then
    echo "== calibrate: only the petals are running. In TouchDesigner select /project1/mapping,"
    echo "   Align page: Calibrate on, Movepetals on, then Test open 0 / 1 moves the real flower."
    echo "   Press Enter (or Ctrl+C) here when done - the petals close."
    read -r _
    exit 0
fi

if [ "$EYE" = mac ]; then
    echo "== starting hand tracking (Mac camera)"
    $PY -u hand_tracker.py > /tmp/flower_hands.log 2>&1 &
    HANDS=$!
else
    # the Pi sends to the Mac's IPv4 address on this network (TouchDesigner and the brain listen there)
    MAC_IP=$(ipconfig getifaddr "$(route -n get "$PI_HOST" 2> /dev/null | awk '/interface:/ {print $2}')" 2> /dev/null)
    MAC_IP=${MAC_IP:-$(ipconfig getifaddr en0)}
    echo "== starting the Pi camera (sees people + hands) -> $MAC_IP"
    ssh $PI "cd $PI_CODE && exec ../.venv/bin/python -u pi_camera.py --mac $MAC_IP" > /tmp/flower_eye.log 2>&1 &
    EYE_JOB=$!
    sleep 6
    grep -q "camera eye" /tmp/flower_eye.log || { echo "the Pi camera did not start:"; tail -5 /tmp/flower_eye.log; }
fi

echo "== starting the brain (microphone + speech + emotion). Ctrl+C stops everything."
$PY -u flower_brain.py --pi "$PI_HOST" --mic "${MIC:-pi}" ${MIC_GAIN:+--mic-gain "$MIC_GAIN"}
