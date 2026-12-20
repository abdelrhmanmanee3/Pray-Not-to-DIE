"""SIM screen: one room with 8 beds and the doctor, a live Gantt strip and live stats.

Mode 1 "Watch the Doctor": the whole wave is computed first with run_wave(),
then its timeline and events are replayed against the clock.
Mode 2 "You're the Doctor": a live WaveSim is stepped one tick at a time and
the player's clicks feed the PlayerChoice scheduler.
Either way the screen only reads `patients`, `timeline` and `events`.
"""
import pygame

import config
from core.engine import SWITCH, WaveSim, run_wave
from core.metrics import compute, patient_metrics
from core.patient import priority_to_pips
from core.schedulers import PlayerChoice, all_schedulers
from game import sprites, ui
from game.clock import SimClock
from game.states.base import State

L = config.LAYOUT["sim"]


def room_background():
    """Code-drawn ward: wooden wall, wainscot, checkered floor."""
    surf = pygame.Surface(pygame.Rect(L["room"]).size)
    w, h = surf.get_size()
    tile = 48
    for y in range(0, h, tile):
        for x in range(0, w, tile):
            light = (x // tile + y // tile) % 2 == 0
            surf.fill((214, 190, 150) if light else (190, 160, 120), (x, y, tile, tile))
    ui.wood(surf, (0, 0, w, 120), plank=30, border=0, rivets=False)
    pygame.draw.rect(surf, (150, 196, 186), (0, 120, w, 40))          # pale green wainscot
    pygame.draw.line(surf, config.C_WOOD_DARK, (0, 160), (w, 160), 6)
    pygame.draw.rect(surf, config.C_IRON, surf.get_rect(), 6)
    return surf


class SimState(State):
    def __init__(self, app, **kwargs):
        super().__init__(app)
        run = app.run
        self.run = run
        self.mode = run.mode
        self.characters = run.characters()
        self.clock = SimClock()
        self.t = 0.0
        if self.mode == config.MODE_WATCH:
            name, _, _, pre = config.ALGORITHMS[run.algorithm_index]
            sched = next(s for s in all_schedulers() if s.name == name)
            self.result = run_wave(run.patients(), sched)        # computed instantly, replayed below
            self.patients = self.result.patients
            self.timeline = self.result.timeline
            self.events = sorted(self.result.events, key=lambda e: e.t)
            self.algorithm, self.preemptive = name, pre
            self.end_time = max(p.finish_time if p.finish_time is not None else p.death_time
                                for p in self.patients)
        else:
            self.sim = WaveSim(run.patients(), config.WAVE_LENGTH, config.CONTEXT_SWITCH_TICKS)
            self.player = PlayerChoice()
            self.patients = self.sim.patients          # live objects, updated by step()
            self.timeline = self.sim.timeline
            self.events = self.sim.events
            self.algorithm, self.preemptive = PlayerChoice.name, False
            self.end_time = None
            self.clock.paused = True       # time starts with the player's first pick
        self.sprites = {p.id: sprites.PatientSprite(self.assets, self.characters[p.id], L["bed_width"])
                        for p in self.patients}
        self.event_index = 0                           # events already shown
        self.log = []                                  # last events, newest last
        self.finished_at = None                        # real time when the wave ended
        self.doctor = pygame.Vector2(L["doctor_home"])          # feet position
        self.doctor_sprite = sprites.DoctorSprite(self.assets)
        self.room = room_background()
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

    def bed_pos(self, pid):
        i = pid - 1
        return (L["bed_x"][i % 4], L["bed_y"][i // 4])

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
        """Clickable area: the bed itself, not the glow above it."""
        x, y = self.bed_pos(pid)
        w = L["bed_width"]
        return pygame.Rect(x - w // 2, y - int(w * 2.05), w, int(w * 2.05))

    # ------------------------------------------------------------ input
    def handle(self, event):
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_SPACE:
                self.clock.toggle_pause()
            elif event.key in (pygame.K_PLUS, pygame.K_EQUALS, pygame.K_KP_PLUS):
                self.clock.faster()
            elif event.key in (pygame.K_MINUS, pygame.K_KP_MINUS):
                self.clock.slower()
            elif self.mode == config.MODE_PLAY and pygame.K_1 <= event.key <= pygame.K_8:
                self.pick(event.key - pygame.K_1 + 1, interrupt=bool(event.mod & pygame.KMOD_SHIFT))
        elif event.type == pygame.MOUSEBUTTONDOWN:
            for i, r in enumerate(self.speed_rects):
                if r.collidepoint(event.pos) and event.button == 1:
                    if i == 0:
                        self.clock.toggle_pause()
                    else:
                        self.clock.set_speed(i - 1)
                    return
            if self.mode == config.MODE_PLAY and event.button in (1, 3):
                for p in self.patients:
                    if self.bed_rect(p.id).collidepoint(event.pos):
                        self.pick(p.id, interrupt=event.button == 3)

    def pick(self, pid, interrupt):
        """Mode 2: choose who the doctor treats next (or interrupt now)."""
        p = next((q for q in self.patients if q.id == pid), None)
        if p is None or self.state_of(p) not in ("waiting", "treating"):
            return
        self.player.next_id = pid
        self.player.interrupt = interrupt
        if self.sim.t == 0:
            self.clock.paused = False      # first pick starts the wave

    # ------------------------------------------------------------ update
    def update(self, dt):
        self.t += dt
        self.clock.advance(dt)
        if self.mode == config.MODE_PLAY and not self.clock.paused:
            # one engine tick starts each time the clock reaches the next whole tick
            while self.clock.time >= self.sim.t and not self.sim.over and not self.sim.all_resolved:
                self.sim.step(self.player)
        self.consume_events()
        for spr in self.sprites.values():
            spr.update(dt)
        self.move_doctor(dt)
        self.check_end()

    def consume_events(self):
        """Play the engine's events whose time has come (animations + log)."""
        while self.event_index < len(self.events) and self.events[self.event_index].t <= self.now:
            e = self.events[self.event_index]
            self.event_index += 1
            if e.kind == "finish":
                self.sprites[e.patient_id].set_state("healing")
            elif e.kind == "death":
                self.sprites[e.patient_id].set_state("dead")
            words = {"arrive": "arrives", "start": "starts treatment", "preempt": "is interrupted",
                     "switch": "is next (context switch)", "finish": "is healed", "death": "DIED"}
            self.log = (self.log + [f"t={e.t:>2}  P{e.patient_id} {words[e.kind]}"])[-7:]

    def doctor_target(self):
        """Where the doctor should stand: beside the bed of the patient on the CPU
        (during a context switch: the patient he is switching to), else home."""
        pid = self.cpu_now()
        if pid == SWITCH and self.mode == config.MODE_PLAY and self.sim.current is not None:
            pid = self.sim.current.id
        if isinstance(pid, int):
            x, y = self.bed_pos(pid)
            return pygame.Vector2(x + L["doctor_offset"][0], y + L["doctor_offset"][1])
        return pygame.Vector2(L["doctor_home"])

    def move_doctor(self, dt):
        speed = 0 if self.clock.paused else self.clock.speed
        delta = self.doctor_target() - self.doctor
        step = config.DOCTOR_WALK_SPEED * dt * speed
        moving = delta.length() > step
        self.doctor = self.doctor + delta.normalize() * step if moving else self.doctor + delta
        cpu = self.cpu_now()
        if self.finished_at is not None:
            anim = "facepalm" if any(self.state_of(p) == "dead" for p in self.patients) else "cheering"
        elif moving:
            if abs(delta.x) > abs(delta.y):
                anim = "walk_right" if delta.x > 0 else "walk_left"
            else:
                anim = "walk_down" if delta.y > 0 else "walk_up"
        elif cpu == SWITCH:
            anim = "writing"            # context switch: saving one patient's notes, reading the next
        elif isinstance(cpu, int):
            anim = "examining"
        elif any(self.state_of(p) == "waiting" for p in self.patients):
            anim = "idle"               # patients wait, nobody picked (Mode 2) or arriving now
        else:
            anim = "watch"              # nobody to treat yet: CPU idle
        self.doctor_sprite.play(anim)
        self.doctor_sprite.update(dt * max(1, speed) if speed else 0)

    def wave_over(self):
        if self.end_time is not None:
            return self.clock.time >= self.end_time
        return (self.sim.all_resolved or self.sim.over) and self.clock.time >= self.sim.t

    def check_end(self):
        if not self.wave_over():
            return
        if self.finished_at is None:
            self.finished_at = self.t
        elif self.t - self.finished_at >= config.SIM_END_DELAY:
            if self.mode == config.MODE_WATCH:
                metrics = compute(self.result)
            else:
                metrics = compute(self.sim.finish(PlayerChoice.name))
                self.preemptive = self.sim.preemptions > 0     # any interrupt -> compare with SRTF
            self.run.record(metrics, self.algorithm, self.preemptive)
            self.app.change("RESULTS")

    # ------------------------------------------------------------ drawing
    def draw_bed(self, surf, p, mouse):
        a = self.assets
        x, y = self.bed_pos(p.id)
        st = self.state_of(p)
        spr = self.sprites[p.id]
        bed = self.bed_rect(p.id)
        if st == "treating":
            ui.glow_rect(surf, bed, config.C_GREEN, 0.9 + 0.5 * ui.pulse(self.t))
        elif self.mode == config.MODE_PLAY and st == "waiting":
            if self.player.next_id == p.id:
                ui.glow_rect(surf, bed, config.C_BLUE, 1.2)
            elif bed.collidepoint(mouse):
                ui.glow_rect(surf, bed, config.C_GLOW, 0.8)
        spr.draw(surf, (x, y), alpha=70 if st == "absent" else 255)

        # name plate under the bed: bed number, BT and priority gems
        plate = pygame.Rect(0, 0, 170, 34)
        plate.midtop = (x, y + 2)
        pygame.draw.rect(surf, config.C_WOOD_DARK, plate, border_radius=5)
        pygame.draw.rect(surf, config.C_IRON_LIGHT, plate, 2, border_radius=5)
        ui.text(surf, a, f"P{p.id}  BT{p.burst}", 22, (plate.x + 8, plate.centery), config.C_CREAM, anchor="midleft")
        ui.gems(surf, plate.x + 98, plate.y + 10, priority_to_pips(p.priority), size=11, gap=2)

        top = y - int(L["bed_width"] * 2.2)       # just above the headboard
        if st == "absent":
            ui.glow_text(surf, a, f"arrives t={p.arrival}", 26, (x, bed.centery), anchor="center")
        elif st == "waiting" and (p.start_time is None or self.now < p.start_time):
            # death rule: must START treatment before the deadline (config.DEADLINE_RANGE);
            # nobody outlives the wave either
            left = max(0.0, min(p.deadline_time, config.WAVE_LENGTH) - self.now)
            frac = min(1.0, left / p.deadline)
            bar = pygame.Rect(x - 60, top, 120, 12)
            pygame.draw.rect(surf, (30, 20, 20), bar, border_radius=4)
            color = config.C_RED if left <= 3 else (230, 160, 60)
            pygame.draw.rect(surf, color, (bar.x, bar.y, int(bar.w * frac), bar.h), border_radius=4)
            ui.glow_text(surf, a, f"dies in {left:.0f}", 24, (x, top - 4), color, glow=(0, 0, 0), anchor="midbottom")
        elif st in ("treating", "waiting"):
            frac = self.treated_so_far(p) / p.burst
            bar = pygame.Rect(x - 60, top, 120, 12)
            pygame.draw.rect(surf, (20, 30, 20), bar, border_radius=4)
            pygame.draw.rect(surf, config.C_GREEN, (bar.x, bar.y, int(bar.w * frac), bar.h), border_radius=4)
            label = "treating" if st == "treating" else "interrupted"
            ui.glow_text(surf, a, label, 24, (x, top - 4), config.C_GREEN if st == "treating" else config.C_GLOW,
                         glow=(0, 0, 0), anchor="midbottom")
        elif st == "healed":
            ui.glow_text(surf, a, "HEALED", 28, (x, top), config.C_GREEN, glow=config.C_GREEN, anchor="midbottom")
        elif st == "dead":
            ui.glow_text(surf, a, "DIED", 30, (x, top), config.C_RED, glow=config.C_RED, anchor="midbottom")
        if self.mode == config.MODE_PLAY and self.player.next_id == p.id and st in ("waiting", "treating"):
            ui.glow_text(surf, a, "NEXT" if not self.player.interrupt else "INTERRUPT", 26,
                         (x, bed.top + 30), config.C_BLUE, glow=config.C_BLUE, anchor="center")

    def draw_doctor(self, surf):
        feet = (int(self.doctor.x), int(self.doctor.y))
        shadow = pygame.Rect(0, 0, 60, 14)
        shadow.center = feet
        pygame.draw.ellipse(surf, (90, 70, 50), shadow)
        rect = self.doctor_sprite.draw(surf, feet)
        if self.cpu_now() == SWITCH:
            ui.glow_text(surf, self.assets, "switching...", 24, (rect.centerx, rect.top - 4), anchor="midbottom")

    def draw_stats(self, surf):
        a = self.assets
        box = pygame.Rect(L["stats"])
        ui.wood(surf, box)
        x = box.x + 30
        y = box.y + 26
        title = "WATCH THE DOCTOR" if self.mode == config.MODE_WATCH else "YOU'RE THE DOCTOR"
        ui.glow_text(surf, a, title, 36, (x, y))
        y += 50
        ui.text(surf, a, f"Wave {self.run.wave}/{config.TOTAL_WAVES}   {self.algorithm}", 28, (x, y))
        y += 40
        ui.text(surf, a, f"Time  t = {int(self.now)} / {config.WAVE_LENGTH}", 30, (x, y), config.C_GLOW)
        y += 44
        cpu = self.cpu_now()
        cpu_txt = "idle" if cpu is None else "context switch" if cpu == SWITCH else f"treating P{cpu}"
        ui.text(surf, a, f"Doctor (CPU): {cpu_txt}", 28, (x, y))
        y += 50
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
            ui.text(surf, a, label, 28, (x, y))
            ui.text(surf, a, f"{v:.2f}" if done else "-", 28, (box.right - 30, y), config.C_CREAM, anchor="topright")
            y += 36
        states = [self.state_of(p) for p in self.patients]
        y += 8
        ui.text(surf, a, f"Healed {states.count('healed')}   Died {states.count('dead')}   "
                         f"Waiting {states.count('waiting')}", 28, (x, y))
        y += 50
        ui.text(surf, a, "EVENTS", 26, (x, y), config.C_GLOW)
        y += 32
        for line in self.log:
            color = config.C_RED if "DIED" in line else config.C_CREAM
            ui.text(surf, a, line, 24, (x, y), color)
            y += 28

    def draw_controls(self, surf):
        a = self.assets
        ui.wood(surf, L["controls"], plank=38, rivets=False)
        cx, cy = L["controls"][0] + 24, L["controls"][1] + L["controls"][3] // 2
        if self.mode == config.MODE_PLAY:
            hint = "Left-click / 1-8: treat next    Right-click / Shift+1-8: interrupt now (costs a context switch)"
        else:
            hint = "SPACE pause    + / - speed"
        ui.text(surf, a, hint, 24, (cx, cy), config.C_CREAM, anchor="midleft")
        mouse = self.app.mouse_pos()
        labels = ["PAUSE"] + [f"{s}x" for s in config.SPEEDS]
        for i, (r, label) in enumerate(zip(self.speed_rects, labels)):
            active = self.clock.paused if i == 0 else (not self.clock.paused and self.clock.speed_index == i - 1)
            ui.signboard(surf, a, r, label, 26, hover=r.collidepoint(mouse), selected=active, chains=False)

    def draw(self, surf):
        surf.fill(config.C_BG)
        room = pygame.Rect(L["room"])
        surf.blit(self.room, room)
        mouse = self.app.mouse_pos()
        for p in self.patients:
            self.draw_bed(surf, p, mouse)
        self.draw_doctor(surf)
        self.draw_stats(surf)
        ui.gantt(surf, self.assets, L["gantt"], self.timeline, config.WAVE_LENGTH, title="GANTT (live)", now=self.now)
        self.draw_controls(surf)
        if self.clock.paused:
            msg = "PICK A PATIENT TO START" if self.mode == config.MODE_PLAY and self.sim.t == 0 else "PAUSED"
            ui.glow_text(surf, self.assets, msg, 80, room.center, anchor="center")
        if self.finished_at is not None:
            ui.glow_text(surf, self.assets, "WAVE OVER", 80, room.center, config.C_GLOW, anchor="center")
