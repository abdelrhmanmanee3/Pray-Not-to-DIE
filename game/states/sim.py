"""SIM screen: the hospital map with 8 beds and the doctor, a live Gantt strip and live stats.

Mode 1 "Watch the Doctor": the whole wave is computed first with run_wave(),
then its timeline and events are replayed against the clock.
Mode 2 "You're the Doctor": a live WaveSim is stepped one tick at a time and
the player's clicks feed the PlayerChoice scheduler.
Either way the screen only reads `patients`, `timeline`, `events` and `walks`:
the engine decides what happens and when (including how long the doctor walks,
the context-switch cost), this screen only animates it.
"""
import pygame

import config
from core.engine import SWITCH, WaveSim, run_wave
from core.metrics import compute, patient_metrics
from core.patient import priority_to_pips
from core.run import save_run
from core.schedulers import SJF, SRTF, PlayerChoice, all_schedulers
from game import effects, sprites, ui, walkers
from game.app import set_cursor
from game.clock import SimClock
from game.map_view import MapView
from game.states.base import State

L = config.LAYOUT["sim"]


class SimState(State):
    def __init__(self, app, replay=None, back=None, **kwargs):
        super().__init__(app)
        run = app.run
        self.run = run
        # Replay from RESULTS: the same wave watched with algorithm number `replay`
        # (Mode 1), not recorded or scored; at the end we go back to `back`.
        self.replay, self.back = replay, back
        self.mode = config.MODE_WATCH if replay is not None else run.mode
        self.characters = run.characters()
        self.clock = SimClock()
        self.t = 0.0
        if self.mode == config.MODE_WATCH:
            name, _, _, pre = config.ALGORITHMS[run.algorithm_index if replay is None else replay]
            sched = next(s for s in all_schedulers() if s.name == name)
            self.result = run_wave(run.patients(), sched, travel=run.travel)   # computed instantly, replayed below
            self.patients = self.result.patients
            self.timeline = self.result.timeline
            self.events = sorted(self.result.events, key=lambda e: e.t)
            self.walks = self.result.walks
            self.algorithm, self.preemptive = name, pre
            self.end_time = max(p.finish_time if p.finish_time is not None else p.death_time
                                for p in self.patients)
        else:
            self.sim = WaveSim(run.patients(), config.WAVE_LENGTH, travel=run.travel)
            self.player = PlayerChoice()
            self.patients = self.sim.patients          # live objects, updated by step()
            self.timeline = self.sim.timeline
            self.events = self.sim.events
            self.walks = self.sim.walks                # grows as the doctor sets off
            self.algorithm, self.preemptive = PlayerChoice.name, False
            self.end_time = None
            self.clock.paused = True       # time starts with the player's first pick
        self.hint_id = None                            # Mode 2: optimal algorithm's pick right now
        self.toast, self.toast_left = "", 0.0          # message for an invalid click
        self.hand_cursor = False
        self.menu_rect = pygame.Rect(L["pause_menu"])
        bx, by, bw, bh = L["pause_button"]
        self.resume_rect = pygame.Rect(self.menu_rect.x + bx, self.menu_rect.y + by, bw, bh)
        self.settings_rect = self.resume_rect.move(0, L["pause_step"])
        self.leave_rect = self.resume_rect.move(0, 2 * L["pause_step"])
        self.menu_rect.h = self.leave_rect.bottom + 60 - self.menu_rect.y     # fit the buttons
        self.map = MapView(self.assets)
        self.show_map_debug = False                    # F3
        bed_w = self.map.bed_rect(1).width
        self.sprites = {p.id: sprites.PatientSprite(self.assets, self.characters[p.id], bed_w)
                        for p in self.patients}
        self.event_index = 0                           # events already shown
        self.log = []                                  # last events, newest last
        self.finished_at = None                        # real time when the wave ended
        self.doctor_sprite = sprites.DoctorSprite(self.assets)
        self.step_timer = 0.0                          # footstep sound countdown
        self.fx = []                                   # running visual effects (game/effects.py)
        # Reaper arm (open, closed); the code-drawn hand stands in if the art is missing
        self.hand_images = (tuple(self.assets.load_raw(p) for p in config.REAPER_HAND_IMAGES)
                            if all(self.assets.exists(p) for p in config.REAPER_HAND_IMAGES) else None)
        self.walk_paths = {}                           # Walk -> screen points along the corridors
        # patients walking in and out (cosmetic). Those arriving at t=0 need a short
        # "doors open" intro before the clock starts, so they can reach their beds.
        self.walkers = walkers.Walkers(self.map, self.assets, self.patients, self.characters)
        self.intro_left = self.walkers.lead            # ticks of intro still to play
        n = len(config.SPEEDS) + 1
        bx, by, bw, bh = L["speed_buttons"]
        self.speed_rects = [pygame.Rect(bx + i * L["speed_step"], by, bw, bh) for i in range(n)]

    # ------------------------------------------------------------ helpers
    @property
    def now(self):
        """Current simulation time in ticks (float)."""
        if self.end_time is not None:
            return min(self.clock.time, self.end_time)
        return min(self.clock.time, self.sim.t)

    @property
    def walk_time(self):
        """Time for the walking patients: negative during the intro, then the clock."""
        return -self.intro_left if self.intro_left > 0 else self.clock.time

    @property
    def intro(self):
        return self.intro_left > 0

    def bed_pos(self, pid):
        """Bottom-centre of patient pid's bed on screen (patient i sleeps in bed i)."""
        return self.map.bed_rect(pid).midbottom

    def state_of(self, p):
        """What the screen shows for patient p at the current time."""
        now = self.now
        if now < p.arrival:
            return "absent"
        if p.death_time is not None and now >= p.death_time:
            return "dead"
        if p.finish_time is not None and now >= p.finish_time:
            return "healed"
        tick = int(now)
        if tick < len(self.timeline) and self.timeline[tick] == p.id:
            return "treating"
        return "waiting"

    def treated_so_far(self, p):
        now = self.now
        tick = int(now)
        done = sum(1 for pid in self.timeline[:tick] if pid == p.id)
        if tick < len(self.timeline) and self.timeline[tick] == p.id:
            done += now - tick
        return min(done, p.burst)

    def cpu_now(self):
        tick = int(self.now)
        return self.timeline[tick] if tick < len(self.timeline) else None

    def bed_rect(self, pid):
        """Clickable area: the bed on the map."""
        return self.map.bed_rect(pid)

    # ------------------------------------------------------------ input
    def handle(self, event):
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_F3:
                self.show_map_debug = not self.show_map_debug
            elif event.key in (pygame.K_SPACE, pygame.K_ESCAPE, pygame.K_p):
                self.clock.toggle_pause()            # pausing opens the pause menu
            elif event.key in (pygame.K_PLUS, pygame.K_EQUALS, pygame.K_KP_PLUS):
                self.clock.faster()
            elif event.key in (pygame.K_MINUS, pygame.K_KP_MINUS):
                self.clock.slower()
            elif self.mode == config.MODE_PLAY and event.key == pygame.K_h:
                self.app.set_setting("hint", not self.show_hint)
            elif self.mode == config.MODE_PLAY and pygame.K_1 <= event.key <= pygame.K_8:
                self.pick(event.key - pygame.K_1 + 1)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.menu_open():
                if self.resume_rect.collidepoint(event.pos):
                    self.clock.paused = False
                    return
                if self.settings_rect.collidepoint(event.pos):
                    self.app.change("SETTINGS", back=(self, "SIM"))   # we stay paused meanwhile
                    return
                if self.leave_rect.collidepoint(event.pos):
                    if self.replay is not None:
                        self.go_back()                 # a replay just returns to the results
                    else:
                        # back to the menu: finished waves stay saved, CONTINUE restarts this wave
                        self.app.change("MENU")
                    return
                if self.menu_rect.collidepoint(event.pos):
                    return
            for i, r in enumerate(self.speed_rects):
                if r.collidepoint(event.pos):
                    if i == 0:
                        self.clock.toggle_pause()
                    else:
                        self.clock.set_speed(i - 1)
                    return
            if self.mode == config.MODE_PLAY:
                for p in self.patients:
                    if self.bed_rect(p.id).collidepoint(event.pos):
                        self.pick(p.id)

    @property
    def show_hint(self):
        return self.app.settings["hint"]

    def menu_open(self):
        """The pause menu shows whenever time is paused, except while Mode 2
        waits for the very first pick."""
        return self.clock.paused and not self.waiting_first_pick() and self.finished_at is None

    def waiting_first_pick(self):
        return self.mode == config.MODE_PLAY and self.sim.t == 0

    def say(self, text):
        self.toast, self.toast_left = text, config.TOAST_SECONDS

    def pick(self, pid):
        """Mode 2: send the doctor to patient pid. If he is busy (treating or walking)
        this is a preemption when the wave allows it (MODE2_PREEMPTION_FROM_WAVE),
        else it only queues who is next. The engine applies it at the next tick."""
        if self.intro:
            self.say("Wait: the patients are still walking in")
            return
        p = next((q for q in self.patients if q.id == pid), None)
        st = self.state_of(p) if p else "absent"
        problem = {"absent": f"Bed {pid} is empty (patient arrives at t={p.arrival})" if p else f"Bed {pid} is empty",
                   "healed": f"P{pid} is already healed",
                   "dead": f"P{pid} has died",
                   "treating": f"The doctor is already treating P{pid}"}.get(st)
        if problem:
            self.say(problem)
            return
        busy = self.sim.current is not None or self.sim.switch_left > 0
        self.player.decide(self.sim.t, pid, interrupt=busy and self.run.preemption_allowed)
        self.app.audio.play("select")
        if self.waiting_first_pick():
            self.clock.paused = False      # first pick starts the wave

    def choosable(self, p):
        return not self.intro and self.state_of(p) == "waiting"

    # ------------------------------------------------------------ update
    def update(self, dt):
        self.t += dt
        if self.intro:
            # doors-open intro: only the walking patients move, the wave clock waits
            if not self.menu_open():
                self.intro_left = max(0.0, self.intro_left - dt * self.clock.speed / config.SECONDS_PER_TICK)
        else:
            self.clock.advance(dt)
        if self.mode == config.MODE_PLAY and not self.clock.paused:
            # one engine tick starts each time the clock reaches the next whole tick
            while self.clock.time >= self.sim.t and not self.sim.over and not self.sim.all_resolved:
                self.sim.step(self.player)
        self.consume_events()
        self.update_hint()
        self.toast_left = max(0.0, self.toast_left - dt)
        if self.mode == config.MODE_PLAY:             # hand pointer over beds that can be chosen
            mouse = self.app.mouse_pos()
            hand = any(self.choosable(p) and self.bed_rect(p.id).collidepoint(mouse) for p in self.patients)
            if hand != self.hand_cursor:
                self.hand_cursor = hand
                set_cursor(hand)
        for spr in self.sprites.values():
            spr.update(dt)
        self.fx = [f for f in self.fx if f.update(dt)]
        self.animate_doctor(dt)
        self.check_end()

    def update_hint(self):
        """Mode 2 hint: who the optimal algorithm would treat now (SRTF if the
        player may interrupt, else SJF). Read-only: it asks the scheduler, nothing more."""
        self.hint_id = None
        if self.mode == config.MODE_PLAY and self.show_hint and not self.sim.over:
            # the queue plus anyone arriving at the tick about to run (e.g. before the first pick)
            queue = list(self.sim.ready) + [p for p in self.patients
                                            if p.arrival == self.sim.t and p not in self.sim.ready]
            best = (SRTF() if self.run.preemption_allowed else SJF()).select(queue, self.sim.current)
            self.hint_id = best.id if best is not None else None

    def consume_events(self):
        """Play the engine's events whose time has come (animations + log)."""
        while self.event_index < len(self.events) and self.events[self.event_index].t <= self.now:
            e = self.events[self.event_index]
            self.event_index += 1
            if e.kind == "finish":
                self.sprites[e.patient_id].set_state("healing")
                self.app.audio.play("heal")
                if config.FX["heal_glow"]:
                    self.fx.append(effects.HealFX(self.bed_rect(e.patient_id), seed=e.patient_id))
                if config.FX["floating_text"]:
                    self.fx.append(effects.FloatText(self.assets, "Healed!", self.float_pos(e.patient_id),
                                                     config.C_GREEN))
            elif e.kind == "death":
                self.sprites[e.patient_id].set_state("dead")
                self.app.audio.play("death")
                if config.FX["death_flicker"]:
                    self.fx.append(effects.DeathFlicker())
                if config.FX["reaper_hand"]:
                    self.fx.append(effects.ReaperHand(self.bed_rect(e.patient_id), self.hand_images))
                if config.FX["floating_text"]:
                    self.fx.append(effects.FloatText(self.assets, "Lost...", self.float_pos(e.patient_id),
                                                     config.C_RED))
                if config.FX["screen_shake"]:
                    self.fx.append(effects.Shake(seed=e.patient_id))
            words = {"arrive": "arrives", "start": "starts treatment", "preempt": "is interrupted",
                     "finish": "is healed", "death": "DIED"}
            line = (f"t={e.t:>2}  doctor walks to P{e.patient_id}" if e.kind == "switch"
                    else f"t={e.t:>2}  P{e.patient_id} {words[e.kind]}")
            self.log = (self.log + [line])[-7:]

    def walk_path(self, walk):
        """Screen points of a walk, from the map's shortest path (cached)."""
        if walk not in self.walk_paths:
            g = self.map.graph
            pts = g.path_points(g.doctor_node(walk.from_id), g.doctor_node(walk.to_id))
            self.walk_paths[walk] = [pygame.Vector2(self.map.to_screen(q)) for q in pts]
        return self.walk_paths[walk]

    def doctor_place(self):
        """(feet position, heading or None, bed patient id or None) at the current time.
        Purely read from the engine's walks: during walk ticks he is part-way along
        the path, otherwise he stands where the last walk ended (desk at the start)."""
        now = self.now
        at = None
        for walk in self.walks:
            if walk.start <= now < walk.end:
                pts = self.walk_path(walk)
                lengths = [(q - p).length() for p, q in zip(pts, pts[1:])]
                dist = sum(lengths) * (now - walk.start) / (walk.end - walk.start)
                for (p, q), seg in zip(zip(pts, pts[1:]), lengths):
                    if dist <= seg and seg > 0:
                        return p + (q - p) * (dist / seg), q - p, None
                    dist -= seg
                return pts[-1], None, walk.to_id
            if walk.end <= now:
                at = walk.to_id
        return pygame.Vector2(self.map.node_screen(self.map.graph.doctor_node(at))), None, at

    def animate_doctor(self, dt):
        speed = 0 if self.clock.paused else self.clock.speed
        _, heading, at = self.doctor_place()
        cpu = self.cpu_now()
        if self.finished_at is not None:
            anim = "facepalm" if any(self.state_of(p) == "dead" for p in self.patients) else "cheering"
        elif heading is not None:
            if abs(heading.x) > abs(heading.y):
                anim = "walk_right" if heading.x > 0 else "walk_left"
            else:
                anim = "walk_down" if heading.y > 0 else "walk_up"
        elif isinstance(cpu, int) and cpu == at:
            p = next(q for q in self.patients if q.id == cpu)
            last_tick = p.finish_time is not None and int(self.now) == p.finish_time - 1
            anim = "writing" if last_tick else "examining"      # notes on the final tick
        elif any(self.state_of(p) == "waiting" for p in self.patients):
            anim = "idle"               # patients wait, nobody picked yet (Mode 2)
        else:
            anim = "watch"              # nobody to treat: CPU idle
        self.doctor_sprite.play(anim)
        self.doctor_sprite.update(dt * speed)
        # sounds: quiet footsteps while walking, a loop while treating
        self.step_timer -= dt * speed
        if anim.startswith("walk") and self.step_timer <= 0:
            self.app.audio.play("footstep")
            self.step_timer = config.FOOTSTEP_INTERVAL
        self.app.audio.loop("treatment", speed > 0 and anim in ("examining", "writing"))

    def walking_ticks(self):
        """Context-switch time so far: ticks spent walking up to now."""
        now = self.now
        return sum(max(0.0, min(now, w.end) - w.start) for w in self.walks if w.start <= now)

    def wave_over(self):
        if self.end_time is not None:
            return self.clock.time >= self.end_time
        return (self.sim.all_resolved or self.sim.over) and self.clock.time >= self.sim.t

    def go_back(self):
        """End a replay: show the RESULTS screen we came from, unchanged."""
        self.app.go_back(self.back)
        self.app.audio.music(config.STATE_MUSIC["RESULTS"])

    def check_end(self):
        if not self.wave_over():
            return
        if self.finished_at is None:
            self.finished_at = self.t
        elif self.t - self.finished_at >= config.SIM_END_DELAY:
            if self.replay is not None:
                self.go_back()
                return
            decisions = []
            if self.mode == config.MODE_WATCH:
                metrics = compute(self.result)
            else:
                metrics = compute(self.sim.finish(PlayerChoice.name))
                self.preemptive = self.run.preemption_allowed   # preemptive wave -> compare with SRTF
                decisions = self.player.decisions               # the player log, kept in the save file
            self.run.record(metrics, self.algorithm, self.preemptive, decisions)
            save_run(self.run)
            self.app.change("RESULTS")

    # ------------------------------------------------------------ drawing
    def draw_bed(self, surf, p, mouse):
        a = self.assets
        x, y = self.bed_pos(p.id)
        st = self.state_of(p)
        spr = self.sprites[p.id]
        bed = self.bed_rect(p.id)
        if st == "treating":
            ui.glow_rect(surf, bed, config.C_GREEN, 0.9 + 0.5 * ui.pulse(self.t), width=10)
        elif self.mode == config.MODE_PLAY and st == "waiting":
            if self.player.next_id == p.id:
                ui.glow_rect(surf, bed, config.C_BLUE, 1.2, width=10)
            elif bed.collidepoint(mouse):
                ui.glow_rect(surf, bed, config.C_GLOW, 0.8, width=10)
        if self.walkers.in_bed(p, self.walk_time):   # empty map bed until they have walked in;
                                                     # healed patients fade out (PatientSprite)
            spr.draw(surf, (x, y + config.BED_DROP))

        # label row above the bed: [number] gems [box], then a thin remaining-time bar.
        # plaque: green = healed, red = died. box: arrival time, then time left to start.
        top = y - spr.bed_height - 6           # top of the bed sprite (taller than the map bed)
        g = L["bed_label_gems"]
        gems_w = 5 * (g + 2)
        row_w = 22 + 4 + gems_w + 4 + 34
        rx = x - row_w // 2
        plaque = pygame.Rect(rx, top - 30, 22, 22)
        edge = {"healed": config.C_GREEN, "dead": config.C_RED}.get(st, config.C_GLOW)
        pygame.draw.rect(surf, ui.patient_color(p.id), plaque, border_radius=4)   # same colour as the Gantt
        pygame.draw.rect(surf, edge, plaque, 2, border_radius=4)
        ui.text(surf, a, str(p.id), 20, plaque.center, (20, 14, 10), anchor="center")
        ui.gems(surf, rx + 26, top - 24, priority_to_pips(p.priority), size=g, gap=2)
        box_text = None
        if st == "absent":
            box_text = (f"t{p.arrival}", config.C_GREY)
        elif st == "waiting" and (p.start_time is None or self.now < p.start_time):
            # death rule: must START treatment before the deadline (config.DEADLINE_RANGE)
            left = max(0.0, min(p.deadline_time, config.WAVE_LENGTH) - self.now)
            box_text = (f"{left:.0f}", config.C_RED if left <= 3 else (240, 170, 60))
        if box_text:
            box = pygame.Rect(rx + 26 + gems_w + 4, plaque.y, 34, 22)
            pygame.draw.rect(surf, (20, 14, 12), box, border_radius=4)
            ui.text(surf, a, box_text[0], 20, box.center, box_text[1], anchor="center")
        if st in ("waiting", "treating"):
            left = 1 - self.treated_so_far(p) / p.burst          # remaining treatment time
            bar = pygame.Rect(x - bed.width // 2, top - 5, bed.width, 5)
            pygame.draw.rect(surf, (20, 20, 20), bar)
            pygame.draw.rect(surf, config.C_GREEN, (bar.x, bar.y, round(bar.w * left), bar.h))
        if self.mode == config.MODE_PLAY and self.player.next_id == p.id and st in ("waiting", "treating"):
            ui.glow_text(surf, a, "NEXT" if not self.player.interrupt else "INTERRUPT", 22,
                         (bed.centerx, bed.centery - 12), config.C_BLUE, glow=(0, 0, 0), anchor="center")
        if self.hint_id == p.id:
            ui.glow_text(surf, a, "HINT", 22, (bed.centerx, bed.centery + 12), config.C_GLOW,
                         glow=(0, 0, 0), anchor="center")

    def float_pos(self, pid):
        bed = self.bed_rect(pid)
        return bed.centerx, bed.top - 10

    def reaper_danger(self):
        """0 = nobody lost in this run so far ... 1 = REAPER_FULL_LOSS of them lost."""
        states = [self.state_of(p) for p in self.patients]
        health = effects.run_health(self.run.records, self.run.wave, states.count("healed"), states.count("dead"))
        return min(1.0, (1 - health) / config.REAPER_FULL_LOSS)

    def draw_doctor(self, surf):
        pos, heading, at = self.doctor_place()
        feet = (int(pos.x), int(pos.y))
        shadow = pygame.Rect(0, 0, 34, 9)
        shadow.center = feet
        pygame.draw.ellipse(surf, (70, 55, 40), shadow)
        # the examining frames face left; beds marked "right" mirror him
        face_right = heading is None and at is not None and self.map.layout["beds"][at]["face"] == "right"
        self.doctor_sprite.draw(surf, feet, flip=face_right)

    def draw_stats(self, surf):
        a = self.assets
        box = pygame.Rect(L["stats"])
        ui.wood(surf, box)
        x = box.x + 22
        y = box.y + 22
        title = "WATCH THE DOCTOR" if self.mode == config.MODE_WATCH else "YOU'RE THE DOCTOR"
        if self.replay is not None:
            title = f"REPLAY: {config.ALGORITHMS[self.replay][1]}"
        ui.glow_text(surf, a, title, 26, (x, y))
        y += 40
        cpu = self.cpu_now()
        cpu_txt = "idle" if cpu is None else "walking" if cpu == SWITCH else f"treating P{cpu}"
        ui.text(surf, a, f"CPU: {cpu_txt}", 24, (x, y))
        y += 32
        ui.text(surf, a, "Switch time", 24, (x, y))     # context switches = walking
        ui.text(surf, a, f"{self.walking_ticks():.0f} ticks", 24, (box.right - 22, y), (190, 190, 190),
                anchor="topright")
        y += 44
        # live averages over the patients who are already healed or dead
        now = self.now
        done = [patient_metrics(p) for p in self.patients
                if (p.finish_time is not None and p.finish_time <= now)
                or (p.death_time is not None and p.death_time <= now)]
        n = max(1, len(done))
        rows = [("Avg waiting", sum(m.waiting for m in done) / n),
                ("Avg turnaround", sum(m.turnaround for m in done) / n),
                ("Avg response", sum(m.response for m in done) / n)]
        for label, v in rows:
            ui.text(surf, a, label, 24, (x, y))
            ui.text(surf, a, f"{v:.2f}" if done else "-", 24, (box.right - 22, y), config.C_CREAM, anchor="topright")
            y += 32
        states = [self.state_of(p) for p in self.patients]
        y += 8
        for label, n in (("Healed", states.count("healed")), ("Lost", states.count("dead")),
                         ("Waiting", states.count("waiting"))):
            ui.text(surf, a, label, 24, (x, y))
            ui.text(surf, a, str(n), 24, (box.right - 22, y), config.C_CREAM, anchor="topright")
            y += 32
        y += 10
        for line in ("Bed: number + priority gems", "Box: arrival, then time left",
                     "to start treatment", "Green bar: treatment left"):
            ui.text(surf, a, line, 18, (x, y), config.C_GREY)
            y += 22
        y += 10
        ui.text(surf, a, "EVENTS", 22, (x, y), config.C_GLOW)
        y += 28
        for line in self.log:
            color = config.C_RED if "DIED" in line else config.C_CREAM
            ui.text(surf, a, line, 19, (x, y), color)
            y += 24

    def draw_controls(self, surf):
        a = self.assets
        ui.wood(surf, L["controls"], plank=35, rivets=False)
        cx, cy = L["controls"][0] + 24, L["controls"][1] + L["controls"][3] // 2
        tag = "REPLAY " if self.replay is not None else ""
        ui.glow_text(surf, a, f"WAVE {self.run.wave}/{config.TOTAL_WAVES}   {tag}{self.algorithm}", 30, (cx, cy),
                     anchor="midleft")
        ui.glow_text(surf, a, f"t = {int(self.now)} / {config.WAVE_LENGTH}", 30, (400, cy), config.C_GLOW,
                     anchor="midleft")
        if self.mode == config.MODE_PLAY:
            busy = "interrupts" if self.run.preemption_allowed else "queues next"
            hint = f"Click bed / 1-8: send doctor (while busy: {busy})    ESC pause menu"
        else:
            hint = "ESC pause    + / - speed    F3 map debug"
        ui.text(surf, a, hint, 22, (620, cy), config.C_CREAM, anchor="midleft")
        mouse = self.app.mouse_pos()
        labels = ["PAUSE"] + [f"{s}x" for s in config.SPEEDS]
        for i, (r, label) in enumerate(zip(self.speed_rects, labels)):
            active = self.clock.paused if i == 0 else (not self.clock.paused and self.clock.speed_index == i - 1)
            ui.signboard(surf, a, r, label, 26, hover=r.collidepoint(mouse), selected=active, chains=False)

    def draw_pause_menu(self, surf):
        a = self.assets
        ui.wood(surf, self.menu_rect)
        ui.glow_text(surf, a, "PAUSED", 56, (self.menu_rect.centerx, self.menu_rect.y + 30), anchor="midtop")
        mouse = self.app.mouse_pos()
        ui.signboard(surf, a, self.resume_rect, "RESUME", 32, hover=self.resume_rect.collidepoint(mouse),
                     chains=False)
        ui.signboard(surf, a, self.settings_rect, "SETTINGS", 32, hover=self.settings_rect.collidepoint(mouse),
                     chains=False)
        leave = "BACK TO RESULTS" if self.replay is not None else "QUIT TO MENU"
        ui.signboard(surf, a, self.leave_rect, leave, 32, hover=self.leave_rect.collidepoint(mouse),
                     color=config.C_RED, chains=False)
        note = ("Replay only: nothing is scored" if self.replay is not None
                else "Finished waves stay saved; this wave restarts")
        ui.text(surf, a, note, 20, (self.menu_rect.centerx, self.leave_rect.bottom + 14), config.C_GREY,
                anchor="midtop")

    def draw(self, surf):
        self.map.draw_background(surf)
        if self.show_map_debug:
            self.map.draw_overlay(surf)
            return
        mouse = self.app.mouse_pos()
        for p in self.patients:
            self.draw_bed(surf, p, mouse)
        # walking patients and the doctor, back to front (lower on screen = in front)
        people = [(y, lambda w=w, walk=walk: w.draw(surf, walk, self.walk_time))
                  for y, w, walk in self.walkers.drawables(self.walk_time)]
        people.append((self.doctor_place()[0].y, lambda: self.draw_doctor(surf)))
        for _, draw in sorted(people, key=lambda item: item[0]):
            draw()
        for f in self.fx:
            if not isinstance(f, effects.DeathFlicker):
                f.draw(surf)
        self.draw_stats(surf)
        ui.gantt(surf, self.assets, L["gantt"], self.timeline, config.WAVE_LENGTH, title="GANTT (live)", now=self.now)
        self.draw_controls(surf)
        if config.FX["reaper_eyes"]:
            effects.draw_reaper_eyes(surf, config.REAPER_EYES, self.reaper_danger(), self.t)
        for f in self.fx:
            if isinstance(f, effects.DeathFlicker):        # on top of everything
                f.draw(surf)
        if self.intro:
            ui.glow_text(surf, self.assets, "THE DOORS OPEN...", 64, L["center_msg"], anchor="center")
        elif self.clock.paused and self.waiting_first_pick():
            ui.glow_text(surf, self.assets, "PICK A PATIENT TO START", 80, L["center_msg"], anchor="center")
        if self.menu_open():
            self.draw_pause_menu(surf)
        if self.toast_left > 0:
            img = self.assets.font(26).render(self.toast, config.FONT_ANTIALIAS, config.C_CREAM)
            box = img.get_rect(midtop=L["toast"]).inflate(36, 18)
            pygame.draw.rect(surf, (40, 16, 16), box, border_radius=8)
            pygame.draw.rect(surf, config.C_RED, box, 3, border_radius=8)
            surf.blit(img, img.get_rect(center=box.center))
        if self.finished_at is not None:
            ui.glow_text(surf, self.assets, "WAVE OVER", 80, L["center_msg"], config.C_GLOW, anchor="center")
        shake = next((f for f in self.fx if isinstance(f, effects.Shake)), None)
        if shake:
            surf.scroll(*shake.offset())                    # move the finished picture a few px
