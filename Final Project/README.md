# Final Project — Flori, the Listening Flower

**Team:** Tzu-Yi (Monica) Wei, Alison Liu

**Help.** We used Claude (AI) to help write and debug the [code](code/), and to model the mechanism: it wrote the CAD scripts
and produced the 3D files in [`hardware/`](hardware/). The concept, design decisions, printing, building, wiring and testing
are our own. The compact mechanism was inspired by a commercial opening flower lamp.
<!-- TODO (check before submitting): is this statement complete and correct for both of you? -->

**Where to find each deliverable**

| Deliverable | Section |
| :--- | :--- |
| 1. Project plan | [Big idea](#concept), [Timeline](#timeline), [Parts needed](#parts-needed), [Fall-back plan](#fall-back-plan) |
| 2. Functioning project | [Final design](#final-design), [videos](#user-testing), [Functional check-off](#functional-check-off) |
| 3. Design process | [Exploration](#exploration-of-ideas), [Design process](#design-process--idea-development), [Iteration](#iteration), [Reflection](#reflection) |
| 4. Archive of code and design files | [Technical development](#technical-development), [Rebuild it from zero](#rebuild-it-from-zero), [`code/`](code/), [`hardware/`](hardware/), [`touchdesigner/`](touchdesigner/), [`Flori_Music/`](Flori_Music/), [`models/`](models/) |
| 5. Video of testing the project | [User testing](#user-testing) |

---

## Concept

**Big idea.** Flori is a mechanical flower that listens to how your day went and answers with movement, light, music and
projection. It opens when you come close and asks *"How was your day?"*. When you finish talking, it closes to take your words
in, then blooms for the emotion it heard: happy, sad, angry or bored. It never answers in words.

**Motivation.** Many people end the day without telling anyone how it felt. Saying it out loud to something that responds is a
small ritual of being heard, without being judged or advised.

**Why a flower, not a robot?**
- **A living beauty.** It is fleeting and full of life, and people relax when they see one.
- **A symbol of care.** We already give flowers to express feelings.
- **The perfect listener.** A flower doesn't speak and doesn't judge.

**Target users.** Anyone at the end of a day, in a shared space such as a lounge, a studio or an exhibition. No app, no login:
walk up and talk.

**One visit**

| Stage | What the visitor experiences | What the system does |
| :--- | :--- | :--- |
| idle | a closed flower in soft blue, a few particles around it | the Pi camera waits for someone to come close |
| greet | the flower opens: *"Hello. How was your day? Tell me how you feel. I'm listening."* | opens the petals, shows the greeting |
| listen | their own words appear on the wall | microphone → speech-to-text |
| process | the flower closes and pulses, the particles are drawn back into it | 5 s of silence → a language model picks the emotion |
| bloom | particles burst out; petals, light, music and color answer the emotion | plays that emotion's scene for 40 s |
| farewell | the flower folds and dims | closes the petals, fades the light |

**Privacy.** Speech and emotion recognition run offline on the laptop. Camera images never leave the Pi, and no picture or
sound is saved.

## Timeline

**Our plan (Nov 11)**

| Date | Milestone | Alison | Monica |
| :--- | :--- | :--- | :--- |
| Nov 15 | First prototypes | TouchDesigner project with particles and basic music response | print the first flower core, test the motor fit and one petal |
| Nov 18 | First connected interaction | Pi ↔ TouchDesigner communication | the prototype petal opens and closes with the motor |
| Nov 22 | First complete experience | voice input and mood detection → music and visuals | assemble the full flower; opening, closing and listening movements |
| Nov 25 | User testing and revisions | refine music and visuals | refine movement and stability, reprint parts |
| Dec 1 | Installation ready | calibrate projection, microphone, speakers; manual fall-back | finish assembly, secure the wiring |
| Dec 14 | Documentation | together | together |

**What happened.** The whole flow first ran on Nov 26, and we kept changing the projection until Dec 7.

| Date | Milestone |
| :--- | :--- |
| Nov 9 / 11 | Concept submitted, teams formed |
| Nov 18 | The flower opens and closes when the proximity sensor is triggered |
| Nov 21 / 24 | Petals cut and wired |
| Nov 25 | Lights work, brightness follows the petals |
| Nov 26 | Petals sprayed and mounted; voice → emotion → bloom works end to end |
| Nov 28 / 29 | Moved to another Raspberry Pi 5; the demo runs from one script; lotus-like sway |
| Nov 30 / Dec 1 | New visuals (wire ball, particles, silhouette); the camera replaces the proximity sensor |
| Dec 2 | [Functional check-off](#functional-check-off) |
| Dec 3 | Projection mapped onto the real flower; one scene per emotion; words only at the start; music library |
| Dec 7 | Set-up in the room, scenes reworked, final presentation |
| Dec 14 | Documentation due |

## Parts Needed

| Part | Used for |
| :--- | :--- |
| Raspberry Pi 5 + 27 W USB-C supply | runs the flower (servo, lights) and the camera |
| SparkFun Servo pHAT (PCA9685) + its own USB-C supply | drives the servo and the light MOSFETs |
| Miuzei MS24 20 kg digital servo, **270° version** | opens / closes all 6 petals through one center rod |
| 3D-printed mechanism (PLA): hub, 6 petal arms, center rod, slider ring, 12 links, servo housing | the mechanism |
| Petals: organza on skeletons of 3 wires each, floral spray paint (blue-purple) | see-through petals that catch the projection, sprayed at the tips and roots |
| 16 mm aluminium-plastic tube | the stem, with the cables inside; the flower itself is glued to the wall |
| Cotton and organza | a cloud at the foot of the flower |
| 2 D4184 MOSFET modules | switch the lights (pHAT ch1 = bulb, ch2 = stamen) |
| 2 USB copper-wire fairy lights (2 m, 20 LEDs) | one inside a ping-pong ball as the "bulb", one as the stamens |
| M4 and M3 screws and nuts, 26-gauge wire, floral tape | joints; petals to arms |
| 22 AWG wire (2- and 3-core), Dupont connectors and crimping tool, heat-shrink | extending the lights and the servo cable |
| USB webcam (on the Pi) | sees people, hands and silhouettes |
| USB microphone (on the Pi) | hears the visitor |
| SparkFun VCNL4040 proximity sensor (Qwiic) | the first presence sensor (optional now) |
| MacBook (Apple silicon) | speech-to-text, emotion model, TouchDesigner |
| Projector | lights the flower and the wall behind it |
| Speaker (connected to the Mac) | the bloom music |

**Changed since the plan:** an MS24 servo instead of a DS3218; a camera instead of the VL53L1X distance sensor, which was not
detected; the laptop is now required; the lights were added.

## Fall-back Plan

If the petals do not move reliably, the flower stays open, and light and projection respond. If the music fails, the projection
alone answers. We also added a replacement for every part:

- **Presence:** Pi camera → VCNL4040 proximity sensor → press Enter on the laptop.
- **Microphone:** Pi USB microphone → the Mac's own (`MIC=mac ./start_demo.sh`).
- **Speech:** Whisper → type the sentence (`flower_brain.py --text`).
- **Hands:** Pi camera → the Mac's own camera (`EYE=mac ./start_demo.sh`).
- **Flower:** projection, music and words run without it (`flower_brain.py --no-pi`).
- **Network:** `alison.local` → the Pi's IP address (`PI_HOST=<ip> ./start_demo.sh`).
- **Projection mapping:** the plain screen output without mapping.

## Exploration of Ideas

### Initial sketches

| How Flori should respond | The flower mechanism and opening motion |
| :---: | :---: |
| <img src="imgs/sketch/emotions.jpg" width="430" alt="Hand-drawn sketch of how the flower responds to happy, sad, angry and bored emotions"> | <img src="imgs/sketch/flower.png" width="430" alt="Hand-drawn flower mechanism sketch showing petals, lights, fabric and servo housing"> |

| The visitor experience storyboard |
| :---: |
| <img src="imgs/sketch/storyboard.png" width="760" alt="Six-panel storyboard showing discovery, approach, expression, listening, response and reflection"> |

These early drawings established the flower's emotional responses, mechanical form and six-step visitor flow.

The user flow in our first plan:

![User flow in six steps: approach, speak, hold, compose, bloom, rest](imgs/user_flow_plan.png)

| In the plan | In the final version |
| :--- | :--- |
| the flower sways while it listens | it stays open while listening and sways in bloom |
| mood *and keywords* choose the visuals and music | one of four emotions does |
| music generated for the moment | 20 chosen tracks, five per emotion |
| visuals on the wall behind the flower | on the flower itself *and* the wall |
| the visitor watches the bloom | they can play with it |

## Design Process & Idea Development

### Making the flower, step by step

| Nov 17 — printing the servo housing (version 2) | Nov 18 — the first petal on the mechanism | Nov 18 — the first petal moves ([video](videos/1118_first_petal_moves.mp4)) |
| :---: | :---: | :---: |
| <img src="imgs/process/1117_printing.jpg" width="250" alt="3D printer with the one-piece servo housing"> | <img src="imgs/process/1118_first_petal.jpg" width="250" alt="One petal on the printed core, with the Pi and the proximity sensor"> | <img src="imgs/process/first_petal_moves.webp" width="250" alt="The petal opens and closes"> |

| Nov 21 — cutting the petals | Nov 24 — adding wires | Nov 25 — wiring the lights (photo: Dec 7) |
| :---: | :---: | :---: |
| <img src="imgs/process/1121_cutting_petals.jpg" width="250" alt="Cutting organza around a cardboard template"> | <img src="imgs/process/1124_petals_with_wires.jpg" width="250" alt="Organza petals with wire skeletons"> | <img src="imgs/process/1207_wiring_mosfet.jpg" width="250" alt="MOSFET module wired to the Servo pHAT"> |

| Nov 25 — the lights are on | Nov 26 — spraying the petals | Nov 26 — all petals on |
| :---: | :---: | :---: |
| <img src="imgs/process/1125_stamen_lights.jpg" width="250" alt="Fairy lights glowing in the middle of the petals"> | <img src="imgs/process/1126_spraying_petals.jpg" width="250" alt="Sprayed petals drying on the floor"> | <img src="imgs/process/1126_all_petals.jpg" width="250" alt="The full flower from above"> |

| Nov 26 — assembling the flower | Dec 1 — before the check-off: a wire ball above the flower | Dec 1 — it reacts to your silhouette ([video](videos/1201_wire_ball_and_silhouette.mp4)) |
| :---: | :---: | :---: |
| <img src="imgs/process/1126_assembling.jpg" width="250" alt="Assembling the flower on the floor, with the Pi and the stem"> | <img src="imgs/process/1201_wire_ball_above_flower.jpg" width="250" alt="Projected wire ball above the flower"> | <img src="imgs/process/wire_ball_silhouette.webp" width="250" alt="A silhouette in front of the wire ball"> |

| Setting up TouchDesigner (photo: Dec 7) | Dec 3 — after the check-off: mapping the flower |
| :---: | :---: |
| <img src="imgs/process/1207_set_up_in_the_room.jpg" width="250" alt="The TouchDesigner network projected over the flower"> | <img src="imgs/process/1203_tracing_the_flower.jpg" width="250" alt="The traced shape projected onto the flower"> |

Moving the flower changes its shape, so we mapped it again in the room on Dec 7.
More: [the petals swaying with their lights on](videos/1203_petals_sway_with_lights.mp4).

### The mechanism, version by version

| Version | Design | Why it changed |
| :--- | :--- | :--- |
| v2 (Nov 11) | 6 petals, Ø150 mm housing with the servo inside | too big; we had seen a compact one in a flower lamp |
| early v3 | compact hub, 5 petals, servo beside the center | the servo stuck out at the side |
| v3 (Nov 14) | 6 petals, Ø84 mm hub, servo centered below | the housing had to change twice, see below |
| v3C (Nov 17) | housing in two halves | final |

**The servo housing took three versions**

![Three versions of the servo housing](imgs/servo_housing_versions.png)

1. **One piece, for a PVC stem.** We then switched to a thinner tube, which no longer fitted.
2. **One piece, for the thin stem.** A hand could not get in through the side window to tighten the screws.
3. **Two halves.** Everything is mounted on the open back half, and the front closes it like a lid.

![The final mechanism, closed (left) and open (right)](imgs/mechanism_closed_open.png)

*The servo (red) pushes the center rod up, and the ring on the rod tilts the petal arms (blue).*

**The other printed parts**

![Hub, center rod, slider ring, petal arm, links, drive link and stamen cap](imgs/printed_parts.png)

### The wiring

The wiring took a lot of trial, and we made the cables ourselves.

- **Lights.** USB fairy lights are always on, but ours had to fade with the petals. We cut off the USB plugs, joined the wires to
  longer red and black ones, and connected them to MOSFET modules that the Pi can dim. The cut wires have no marked + and −, so we
  found them by trying: if a string stays dark, swap its two wires.
- **Servo cable.** The servo's own cable was too short. We made an extension and crimped the Dupont connectors by hand. The bare
  cable goes through the stem first and gets its connector afterwards.
- **Power.** The lights first took their power from the Pi, which restarted as they reached full brightness. Giving the Servo pHAT
  its own USB-C supply solved it.
- **Brightness.** Full brightness was too strong, so we capped it at 50 %.

<img src="imgs/pi_servo_phat.jpg" width="320" alt="Servo pHAT on the Pi, with the servo cable on channel 0">

*The servo cable on channel 0 of the Servo pHAT.*

### The big decisions

- **From sensor to camera.** The sensor only worked within 10 cm. The camera sees people from over a metre away, and their hands
  and silhouette too.
- **From screen to flower.** The visuals began as a ball floating next to the flower. Now the flower *is* the visual.
- **From standing to on the wall.** The stand tipped over and the stem bent, so we glued the flower to the wall.
- **From words to no words.** Only the greeting and the visitor's own words are left.
- **From mirroring to answering.** Angry used to mean red and sad blue. Now each bloom leads somewhere else.

### What each bloom should do for the visitor

For each emotion we asked what the visitor might need, then looked for an image that says it without words:

- **Sad → strength to grow.** Rain waters the ground, and small flowers grow.
- **Angry → calm.** Slow ripples to follow, as in meditation. The color comes from a calming exercise: imagine a red dot slowly
  turning blue.
- **Bored → something fresh.** Many colors, with large and small particles.
- **Happy → dance together.** Warm colors, and the only bloom where the visitor's silhouette joins in.

## Technical Development

The system has two halves that talk over OSC (UDP) on the same Wi-Fi:

```mermaid
flowchart LR
    subgraph Pi["Raspberry Pi 5 (physical flower)"]
        osc[flower_osc.py<br/>servo + lights]
        cam[pi_camera.py<br/>USB camera, MediaPipe]
        mic[USB microphone]
    end
    subgraph Mac["MacBook"]
        brain[flower_brain.py<br/>Whisper, Ollama,<br/>state machine]
        td[TouchDesigner<br/>visuals, words, music,<br/>projection mapping]
    end
    cam -- "/seen (someone close)" --> brain
    mic -- "live sound (ssh)" --> brain
    cam -- "/hands, silhouette mask" --> td
    brain -- "/open /light" --> osc
    brain -- "/state /prompt /transcript /emotion /petals" --> td
    td -- "music levels" --> brain
    td --> projector[(Projector)]
    td --> speaker[(Speaker)]
```

| Port | From → to | Messages |
| :--- | :--- | :--- |
| 7000 | brain → Pi `flower_osc.py` | `/open 0-1`, `/light 0-1` |
| 7001 | brain / Pi camera → TouchDesigner | `/state /prompt /transcript /emotion /voice /level /petals`, `/hands` |
| 7003 | Pi camera → TouchDesigner | silhouette mask (UDP, 96×72 bytes) |
| 7100 | Pi camera / TouchDesigner → brain | `/seen`, `/presence`, music levels |
| ssh | Pi microphone → brain | live 16 kHz sound, not saved |

### Part 1 — The physical flower (Raspberry Pi)

**Mechanism.** One servo turns a drive link that pushes a center rod up and down; a slider ring on the
rod moves the six petal arms. The servo only needs about −40° … +20° around its middle.
Print files and assembly steps: [Rebuild it from zero](#rebuild-it-from-zero).

**Servo + calibration** — [`servo_flower.py`](code/servo_flower.py)
- MS24 270° servo on Servo pHAT channel 0 (0.5–2.5 ms pulse). Angles are offsets from the middle (135°).
- Calibrated by hand with `jog`: **closed = −40°, open = +20°** (`flower_calib.json`; first +30°, reduced on Dec 3).
- The last position is saved to `flower_state.json`, so the servo never jumps on start-up, which could break the links.

**Lights** — [`light_test.py`](code/light_test.py), [`flower_light.py`](code/flower_light.py)
- Two MOSFET modules on pHAT channels 1 (bulb) and 2 (stamen), PWM at the servo's 50 Hz.
- Brightness follows how far open the petals are, with gamma 2.2 and a 50 % cap (full on was too bright).

**OSC server on the Pi** — [`flower_osc.py`](code/flower_osc.py)
- Listens on 7000 (and 9000) for `/open`, `/light`, `/bulb`, `/stamen`.
- Moves the servo at most 40°/s (full open/close ≈ 2 s), smooths the light, saves the position.
- **Glide:** targets arrive unevenly over Wi-Fi. A speed limit and a critically damped spring turn them into one soft movement.
- The servo board and the proximity sensor share one I2C bus; a lock makes them take turns.
- Closes the petals and turns the light off when it is stopped.
- Also reads the VCNL4040 and sends `/presence` back (when the sensor is attached).

**Camera eye** — [`pi_camera.py`](code/pi_camera.py) (MediaPipe Tasks on the Pi 5, ~13 fps)
- Face detector → "someone within ~1.4 m" (`/seen`: face ≥ 8 % of the picture width), with a body-silhouette
  fallback (≥ 12 % of the picture) for turned-away faces.
- Dark pictures are brightened before detection.
- Hand landmarker → palm positions, speeds and pinch (thumb–index) → `/hands` to TouchDesigner.
- Selfie segmenter → a small silhouette mask → TouchDesigner. No image is ever stored or sent.

**Power lessons.** Plug in the Pi's 27 W supply first, wait for it to boot, *then* the pHAT supply. The other way round the Pi only
gets 3 A and restarts when the lights are full. Always run `sudo shutdown -h now` before unplugging.

### Part 2 — The brain and TouchDesigner (Mac)

**Brain** — [`flower_brain.py`](code/flower_brain.py)
- State machine: idle → greet → listen → process → bloom → farewell → cooldown.
- Hearing: live sound from the Pi's USB microphone. Low rumble (< 120 Hz) is cut, the loudness threshold follows
  the room's background noise, and quiet or far voices are amplified before recognition.
- Speech: `faster-whisper` small.en on the Apple GPU, voice-activity filter. Listening ends after 5 s of silence,
  or after 7 s without new words (a noisy room is never silent).
- Emotion: local **Ollama `qwen2.5:1.5b`** returns one of happy / sad / angry / bored + intensity.
- Petals: one open–close cycle every 7 s (happy), 12 s (sad) or 14 s (bored). Angry slows from 6.5 to 12.5 s as it calms down.
  The music nudges the speed by ±12 %.

**TouchDesigner** (2025, Non-Commercial, 1280×720) — built entirely by scripts, run in the Textport:

| Script | Builds |
| :--- | :--- |
| [`td_setup_music.py`](code/td_setup_music.py) | `/project1/music`: the song per emotion, loudness levels |
| [`td_setup_emotion.py`](code/td_setup_emotion.py) | `/project1/emotion`: OSC in, the greeting and live transcript, song choice, music kick (audioAnalysis palette), hands and silhouette from the Pi camera, full-screen projector window. |
| [`td_setup_mapping.py`](code/td_setup_mapping.py) | `/project1/mapping`: the projection — water light on the flower, particles from its edge, the four emotion scenes, Kantan Mapper (flower) + Stoner (wall) |
| [`td_dev_bridge.py`](code/td_dev_bridge.py) | development helper: run snippets / save frames from outside TD (local only) |

**Projection mapping** — [`td_setup_mapping.py`](code/td_setup_mapping.py)
- **Kantan Mapper** (TouchDesigner's built-in mapper): we trace the opened flower on the projector and the
  shape is filled with the flower picture.
- The picture inside the shape is "water light": a calm blue with caustic ripples, turning towards the emotion's
  colour in bloom, stronger with the music's kick and brighter as the petals open.
- Particles are emitted from **the edge of the traced shape** (read back from the mapped picture every frame), so
  they follow when the shape is changed. They are drawn back into the flower in *process* and burst out in *bloom*.
- The wall layer holds the words and the emotion's scene.
- Look and alignment are saved to `mapping_calib.json`, the Kantan shape and the wall warp to `mapping_*.tox`.
  The shape only fits while the projector and the flower stay where they are; moving either means tracing again.

### Music

[`Flori_Music/`](Flori_Music/) has 20 tracks, five per emotion, one picked at random each bloom: playful (happy), calm and
hopeful (sad), meditative (angry), jazz and bossa nova (bored). All tracks are by **Kevin MacLeod (incompetech.com)**, licensed under
[Creative Commons: By Attribution 4.0](https://creativecommons.org/licenses/by/4.0/) — per-track credits in
[`Flori_Music/CREDITS.txt`](Flori_Music/CREDITS.txt).

### Visuals per emotion (bloom)

| Emotion | Idea | Flower | Wall | Particles |
| :--- | :--- | :--- | :--- | :--- |
| angry | let the anger ebb away | muted rose red → plum → violet → calm blue, over ~30 s | slow, wide ripples in the same changing colour | fewer, slower |
| sad | rain makes things grow | soft blue | rain → the ground is watered → a row of small, warm flowers grows and opens, and the rain eases | none: only rain and flowers |
| happy | dance together | warm gold | the visitor's glowing silhouette with an afterimage | lively; parted, pushed and swirled by the visitor's body |
| bored | something to play with | flowing pastel colours | — | pastel, small and large; they sink and bounce a little, and a waving hand sweeps them along |

### How to run

1. Pi: 27 W supply → wait 30 s → pHAT supply. Mac on the same Wi-Fi.
2. TouchDesigner: open the saved project ([`flower_final.toe`](touchdesigner/flower_final.toe)), or build it in a new one by running `td_setup_music.py`,
   `td_setup_emotion.py` and `td_setup_mapping.py` (in this order) in the Textport; the folder path at the top of
   the scripts must match your computer. Open `/project1/emotion/window`: it fills the projector.
   If the projector or flower has moved: `./start_demo.sh calibrate`, open the flower, and trace it again in Kantan.
3. `cd "Final Project/code" && ./start_demo.sh` → answer where the petals are (`c` / `o`).
   It starts Ollama, the Pi flower, the Pi camera, the Pi microphone and the brain. When it says `ready`, step in
   front of the camera (or press Enter to pretend someone did). Ctrl+C stops everything and closes the flower.
   `./start_demo.sh calibrate` runs only the petals (for lining up the projection).
4. Before unplugging the Pi: `ssh pi@alison.local 'sudo shutdown -h now'`.

### Rebuild it from zero

**1. Print the flower** — all PLA, 4 walls, 40 % infill. The STL files in [`hardware/stl/`](hardware/stl/) already lie in
print direction; `_x6` in a name means print six. Editable versions are in [`hardware/step/`](hardware/step/)
(`00_assembly_closed.step` shows how everything fits together).
The CadQuery script of the final version was lost, so to change a part, edit its STEP file (e.g. in Onshape). Two scripts of
earlier versions are in [`hardware/older_scripts/`](hardware/older_scripts/).

| File | Part | Support |
| :--- | :--- | :--- |
| `01_hub_x1` | hub with 6 hinges and the guide for the center rod | tree, under the hinges |
| `02a_pod_back_x1` + `02b_pod_front_x1` | servo housing in two halves; the back one holds the servo | tree |
| `03_center_rod_x1` | center rod, Ø19 mm | tree + brim |
| `04_slider_ring_x1` | slider ring on the rod | under the ears |
| `05_petal_arm_x6` | petal arms, with holes for the petal wires | none |
| `06_link_x12` | links, two per petal | none |
| `08_drive_link_x1` | from the servo horn to the center rod | none |
| `09_stamen_cap_x1` | holder for the stamen lights | none |

| Screws | Where |
| :--- | :--- |
| 18 × M4×12 + nut | hub hinges (6), petal arm–links (6), slider ring–links (6) |
| 1 × M4×16 or 20 + nut | center rod–drive link |
| 1 × M3×10 + nut | servo horn–drive link, in the hole 19.3 mm from the shaft |
| 1 × M3 | side of the slider ring, locks it on the rod |
| 3 × M3×10 + nut | hub–housing |
| 4 × M3×25 | front half–back half, plus 8 pins of 9 mm cut from 1.75 mm filament to line them up |
| 4 × M3×12 + nut, 1 × M3×10 self-tapping | clamp the stem and stop it from turning |
| the servo's own 4 screws | servo–back half |

**2. Assemble**
1. Screw the servo into the *back* half and lead its cable down through the hole in the floor. Leave the horn off.
2. Put the center rod through the hub from above, and the slider ring on the rod (not locked yet).
3. Mount the six petal arms on the hub, each with a link on both sides, and the links on the slider ring.
   The joints should turn freely without wobbling, so don't tighten them fully.
4. Screw the drive link to the rod, put the hub on the back half and fix it with one screw.
5. Run `servo_flower.py center` (after step 4 below), *then* attach the horn, about level, and connect the drive link.
   The screw that holds the horn on the servo must be tight.
6. Turn the servo slowly (`servo_flower.py jog`) to the closed position, adjust the height of the slider ring and lock it.
7. Put the filament pins in, close the front half and fasten the remaining screws. Clamp the stem in the socket below.
8. Cut the petals from organza around a cardboard template and add three wires to each. Sew each petal's three wires to its arm with 26-gauge wire through the 3 × 3 holes, and cover with floral tape.
9. Spray the tips and the roots of the petals blue-purple with floral spray paint.
10. Glue the flower to the wall, where the projector can reach both the petals and the wall around them.

**3. Wire** — everything goes on the Servo pHAT, which sits on the Pi:

| pHAT | Goes to |
| :--- | :--- |
| channel 0 | servo (black GND, red 5V, white SIG) |
| channel 1 | SIG and GND → MOSFET module 1 → bulb (leave the 5V pin free) |
| channel 2 | SIG and GND → MOSFET module 2 → stamen lights (leave the 5V pin free) |
| channel 15 | 5V and GND → power input (VIN+ / VIN−) of both MOSFET modules |
| USB-C | its own power supply (needed: without it the lights restart the Pi) |
| Pi USB ports | webcam, microphone |

- **Lights:** cut each string about 3 cm from its USB plug. Slide on heat-shrink, join both wires to 22 AWG stranded wire (red and
  black) and connect them to OUT+ / OUT− of its module. If it stays dark, swap the two wires.
- **MOSFET modules:** solder two header pins into J1 and connect them to SIG and GND of the channel. Use logic-level modules
  (D4184): the Pi's 3.3 V signal does not fully switch an IRF520.
- **Servo extension:** 22 AWG 3-core cable. Pull it through the stem, *then* crimp the Dupont connectors.
- **Route:** stamen cap → hollow rod → housing → stem → Pi. Leave about 3 cm of slack, because the rod moves.
- **Test** with `light_test.py 1` (bulb) and `light_test.py 2` (stamens) before closing the housing.

**4. Set up the Pi** (Pi 5, Raspberry Pi OS, user `pi`, host name `alison`; another name has to be changed in
`start_demo.sh`, `flower_brain.py` and the `td_setup_*.py` files)
- Turn on I2C (`sudo raspi-config` → Interface Options) and let the Mac log in without a password
  (`ssh-copy-id pi@alison.local`).
- From the Mac, in `Final Project/`: `ssh pi@alison.local 'mkdir -p ~/flower'`, then
  `scp -r code models pi@alison.local:~/flower/`
- On the Pi: `cd ~/flower && python3 -m venv .venv && .venv/bin/pip install -r code/requirements.txt`
- Calibrate: `cd code && ../.venv/bin/python servo_flower.py jog` saves closed / open to `flower_calib.json`. This file
  is different for every flower, so it is not in the repo. `start_demo.sh` also has the two angles (−40 and 20): change them there too.
- The microphone is ALSA card `Device` (check with `arecord -l`); another name goes in `PI_MIC` in `flower_brain.py`.

**5. Set up the Mac** (Apple silicon), in `Final Project/`
- `python3.12 -m venv mac-venv && mac-venv/bin/pip install -r code/requirements-mac.txt`
- `brew install ollama && ollama pull qwen2.5:1.5b`
- Install TouchDesigner 2025 (the free Non-Commercial version), change `CODE_DIR` at the top of `td_setup_emotion.py`
  and `td_setup_mapping.py` to your folder, and run the three scripts (see *How to run*).

**6. Line up the projection and start** — place the projector, trace the open flower in Kantan, then `./start_demo.sh`.

## Functional Check-off

The whole loop runs from one script: come close → greeting → talk → bloom.

**Feedback from the professor and the TAs (Dec 2)**

| What they said | What we changed |
| :--- | :--- |
| A flower that moves is very cool: focus on it | the flower is the center, everything else supports it |
| The projection was distracting and separate from the flower | it is mapped onto the petals, and particles come from the flower's edge; the wire ball is gone |
| A flower should not talk | it answers with movement, light and music; only the greeting is left |

Without words, it says three things:

1. **"I heard you."** The petals close.
2. **"I am taking it in."** The particles are drawn back into the flower, and it pulses softly ([video](videos/test_2_sad.mp4)).
3. **"This is my answer."** The particles burst out, the petals open and the music starts.

We had felt the first problem too: the day before, Monica suggested to Alison to trace the flower's outline and let the
particles spread out from it. The mapping ran on the real petals on Dec 3.

## User Testing

We planned to test with 3–5 people. In the end we had two rounds, and more than ten people tried the final version.

| | Round 1: check-off (Dec 2) | Round 2: final show (Dec 7) |
| :--- | :--- | :--- |
| Who | the professor and the TAs | more than ten visitors |
| What worked | a flower that moves is very cool | most people liked it |
| What did not | the projection was distracting; a flower should not talk | the camera was too low and often missed people; the emotion was not always right |
| What we changed | projection on the flower, no answers in words ([details](#functional-check-off)) | raised the camera during the show |
| Next step | — | a more accurate language model, as visitors suggested |

**Videos from the final show.** Click a title to play it.

| [Bored (a full visit)](videos/test_1_bored_full_visit.mp4) | [Sad](videos/test_2_sad.mp4) |
| :---: | :---: |
| <img src="imgs/final/bored.webp" width="380" alt="The particles go back into the flower, then large and small pastel particles burst out"> | <img src="imgs/final/sad.webp" width="380" alt="The particles go back into the flower, then it rains"> |
| greeting → talking → taking it in → pastel colors | *"I'm sad"* → the particles are drawn back → rain |

| [Happy](videos/test_3_happy.mp4) | [Angry](videos/test_4_angry.mp4) |
| :---: | :---: |
| <img src="imgs/final/happy.webp" width="380" alt="A visitor's glowing silhouette next to the flower pushes the particles away"> | <img src="imgs/final/angry.webp" width="380" alt="Ripples and flower change from purple to blue"> |
| the visitor's silhouette pushes the particles away | ripples and petals turn from purple to blue |

**How the petals move.** A voltage problem in the room kept the petals from moving much that day. This is our own test of the
angry bloom on Dec 3, an earlier version in blue ([video](videos/1203_projection_on_the_petals.mp4)):

<img src="imgs/process/projection_on_petals.webp" width="320" alt="The petals open and close in blue light with ripples around them">

## Iteration

The changes came from the [two rounds of testing](#user-testing) and from our own trials on the real petals.

**Interaction**

| Before | Problem | Now |
| :--- | :--- | :--- |
| Proximity sensor | only worked within ~10 cm | camera, ~1.4 m, tuned for a dark room |
| Camera placed too low | often missed people at the final show | raised it during the show |
| Text in every stage, at the bottom | a flower should not talk; the flower also blocked the text | only the greeting and the visitor's words, at the top |
| The Mac's microphone | too far from the visitor | USB microphone next to the flower, with noise filtering and automatic gain |

**Physical flower**

| Before | Problem | Now |
| :--- | :--- | :--- |
| Petals followed the music's loudness | they twitched | slow lotus-like sway; the music only nudges the speed |
| Servo followed each network message | stop-and-go movement | soft start and stop |
| Open at +30° | opened too wide | +20° |
| Free-standing flower on a thin stem | it tipped over and the stem bent | glued to the wall |

**Projection**

| Before | Problem | Now |
| :--- | :--- | :--- |
| A drawn flower, aligned with sliders | hard to line up with the real petals | trace the real flower and fill the shape with light |
| Wire ball behind the flower | distracting, separate from the flower | removed; particles come from the flower's edge |
| Few, soft particles | too dark and blurry on the wall | more, sharper and brighter |

**The four blooms**

- **Angry:** calm teal → red washing to blue → a softer rose, plum, violet, blue.
- **Sad:** rain, flowers and particles → no particles → a garden of 26 flowers → back to a few small ones.
- **Happy:** a silhouette to look at → a silhouette that pushes the particles.
- **Bored:** ten small copies of the visitor → bouncing balls → fewer pastel particles that flow when a hand waves.

**Known issues and next steps**

- The flower does not always pick the right emotion. Next we would try a larger language model and check how well the speech is
  understood.
- The camera has to be high enough to see people's faces.
- After taking the servo horn off, calibrate again (`servo_flower.py jog`), or the servo can push against the links.
- The order of plugging in the power matters (see *Power lessons*).

## Final Design

<img src="imgs/final/flori.jpg" width="520" alt="Flori in the angry bloom, turning from purple to blue, with ripples and particles around it">

*Flori in the angry bloom, on its way from red to blue.*

Flori grows out of a cloud of cotton and organza, and the projector paints its petals and the wall around it.
See all four blooms in the [test videos](#user-testing).

## Reflection

### Monica

**What I learned: focus on one thing.** The functional check-off was our turning point. Before it we wanted to do everything,
and the result was too scattered to feel like one piece. The professor's feedback made us put the mechanical flower at the
center, and everything else fell into place around it. I will take this to other projects too: instead of adding every
feature, pick one and make it as good as possible.

**The hardest part: the hardware.** This was my first time 3D printing, and many prints failed. I was also new to designing
mechanisms, which is why the housing went through so many versions. The design still had a weakness at the final show: it was
hard to repair on the spot, because we had to take the whole flower apart.

**What I would do differently: design the flower as a whole.** Our first sketches only considered the printed parts. They left out
everything that had to work with them: the wiring, the servo, the screws, the stem that plugs in below, and the weight the stem
has to balance. Next time I would design all of these together from the start, so that the flower is easier to build and can be
opened, repaired and put back together quickly.

### Alison

**What I learned: the flower is the protagonist.** At first, I focused mainly on making the TouchDesigner visuals look cool.
The check-off helped me realize that the projection should support the flower, not compete with it for attention. I learned
to treat every visual and sound as part of the flower's response, so the software reinforces the physical flower as the center
of the experience.

**The hardest part: connecting technical choices to visitor experience.** It was difficult to judge what was working from
inside the system when the real questions were whether visitors understood the flower and felt a response. Removing the
separate wire ball, mapping the projection onto the petals and then reducing the text took several rounds of experimentation.
We also had to adapt quickly when the camera missed visitors and the voltage problem limited the petals at the final show.

**What I would do differently: test the full experience earlier and more often.** I would place the camera, projection and
microphone around real visitor positions before final assembly, and test with people as soon as a rough version runs. I would
also keep a simpler fallback at every stage, especially for emotion recognition and lighting, so that the flower still gives
a clear response when one part does not work perfectly.

## Group Work Distribution

| Member | Contributions |
| :--- | :--- |
| Tzu-Yi (Monica) Wei | 3D modeling and printing, wiring, programs on the Pi, later versions of the TouchDesigner visuals |
| Alison Liu | first version of the TouchDesigner visuals, music library |
| Together | visitor flow, the four emotions and how each one responds, deciding how to improve the visuals, projection mapping, petals, assembling the flower |
