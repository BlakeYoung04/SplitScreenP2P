"""
SplitScreenP2P Lightweight Hardware-Accelerated UI
Built with Pygame-CE (SDL2). Provides Launcher GUI, Host Monitor, and Client Viewport.
"""

import os
import sys
import time
import tkinter as tk
from tkinter import ttk
import pygame
import cv2
import numpy as np
from typing import Optional, Tuple
from splitscreen_p2p.network import HostServer, StreamClient
from splitscreen_p2p.capture import (
    MODE_4P_QUADRANT,
    MODE_2P_HORIZONTAL,
    MODE_2P_VERTICAL
)
from splitscreen_p2p.p2p_wifi import get_local_ip_addresses, get_wifi_direct_instructions


class AppUI:
    """Main UI application for launcher, host monitor, and client renderer."""
    def __init__(self):
        self.screen_w = 1000
        self.screen_h = 650
        self.screen = None
        self.clock = None
        self.font_large = None
        self.font_med = None
        self.font_small = None
        self.font_mono = None

        # UI State
        self.state = "LAUNCHER"  # "LAUNCHER", "HOST", "CLIENT"
        self.show_wifi_help = False
        self.host_server: Optional[HostServer] = None
        self.stream_client: Optional[StreamClient] = None

        # Launcher inputs
        self.input_ip = ""
        self.input_active = False
        self.selected_split_mode = MODE_4P_QUADRANT
        self.force_demo = False
        self.default_broadcast_fullscreen = False
        self.hud_visible = True
        self.fullscreen = False

    def _init_pygame(self, caption: str):
        """Initializes Pygame-CE window and fonts for Host Monitor or Client Viewport."""
        pygame.init()
        pygame.font.init()
        pygame.display.set_caption(caption)
        self.font_large = pygame.font.SysFont("Segoe UI", 28, bold=True)
        self.font_med = pygame.font.SysFont("Segoe UI", 20, bold=True)
        self.font_small = pygame.font.SysFont("Segoe UI", 16)
        self.font_mono = pygame.font.SysFont("Consolas", 14)
        self.screen = pygame.display.set_mode((self.screen_w, self.screen_h), pygame.RESIZABLE)
        self.clock = pygame.time.Clock()

    def run_launcher(self):
        """Displays native OS launcher to pick Host or Client mode."""
        local_ips = get_local_ip_addresses()
        ip_display = ", ".join(local_ips) if local_ips else "127.0.0.1"

        while self.state == "LAUNCHER":
            action = {"mode": None, "ip": None}

            root = tk.Tk()
            root.title("SplitScreenP2P - Off-Grid Game Streamer")
            root.resizable(False, False)

            main_frame = ttk.Frame(root, padding=16)
            main_frame.pack(fill="both", expand=True)

            # Header
            ttk.Label(
                main_frame,
                text="SplitScreenP2P",
                font=("Segoe UI", 16, "bold"),
            ).pack(anchor="w")
            ttk.Label(
                main_frame,
                text="Off-Grid Peer-to-Peer Split-Screen Desktop Streamer",
            ).pack(anchor="w", pady=(0, 12))

            # Two-column container
            cols = ttk.Frame(main_frame)
            cols.pack(fill="both", expand=True)
            cols.columnconfigure(0, weight=1, uniform="col")
            cols.columnconfigure(1, weight=1, uniform="col")

            # --- Host Frame ---
            host_frame = ttk.LabelFrame(cols, text="Host Game Stream", padding=12)
            host_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 8))

            ttk.Label(
                host_frame,
                text="Captures display, partitions viewports,\nand streams slices to connected peers.",
            ).pack(anchor="w", pady=(0, 10))

            ttk.Label(host_frame, text="Your Direct IP(s):").pack(anchor="w")
            ttk.Label(host_frame, text=ip_display, font=("Consolas", 10)).pack(
                anchor="w", pady=(0, 10)
            )

            ttk.Label(host_frame, text="Split Mode: 4-Player Quadrants").pack(
                anchor="w", pady=(0, 10)
            )

            var_full = tk.BooleanVar(value=self.default_broadcast_fullscreen)
            var_demo = tk.BooleanVar(value=self.force_demo)

            ttk.Checkbutton(
                host_frame,
                text="Broadcast Fullscreen to all clients",
                variable=var_full,
            ).pack(anchor="w", pady=2)
            ttk.Checkbutton(
                host_frame,
                text="Use Built-in Demo Canvas",
                variable=var_demo,
            ).pack(anchor="w", pady=(2, 12))

            def on_start_host():
                self.default_broadcast_fullscreen = var_full.get()
                self.force_demo = var_demo.get()
                action["mode"] = "HOST"
                root.destroy()

            ttk.Button(
                host_frame, text="Start Host Server", command=on_start_host
            ).pack(fill="x", side="bottom", ipady=4)

            # --- Client Frame ---
            client_frame = ttk.LabelFrame(cols, text="Join Peer Stream", padding=12)
            client_frame.grid(row=0, column=1, sticky="nsew", padx=(8, 0))

            ttk.Label(
                client_frame,
                text="Receives your assigned quadrant stream\nand forwards your gamepad to the host.",
            ).pack(anchor="w", pady=(0, 10))

            ttk.Label(
                client_frame, text="Host IP (leave blank for auto-discovery):"
            ).pack(anchor="w", pady=(0, 4))

            var_ip = tk.StringVar(value=self.input_ip)
            ip_entry = ttk.Entry(client_frame, textvariable=var_ip, font=("Consolas", 10))
            ip_entry.pack(fill="x", pady=(0, 10))

            ttk.Label(
                client_frame, text="Controller: Auto-detects Xbox, PS, or WASD"
            ).pack(anchor="w", pady=(0, 12))

            def on_start_client(_event=None):
                self.input_ip = var_ip.get().strip()
                action["mode"] = "CLIENT"
                action["ip"] = self.input_ip or None
                root.destroy()

            ip_entry.bind("<Return>", on_start_client)

            ttk.Button(
                client_frame, text="Connect to Host", command=on_start_client
            ).pack(fill="x", side="bottom", ipady=4)

            # --- Wi-Fi Direct Help Dialog ---
            def open_wifi_help(_event=None):
                dlg = tk.Toplevel(root)
                dlg.title("Off-Grid Wi-Fi Direct / Hotspot Setup")
                dlg.resizable(False, False)
                dlg.transient(root)
                dlg.grab_set()

                body = ttk.Frame(dlg, padding=16)
                body.pack(fill="both", expand=True)

                ttk.Label(
                    body,
                    text="Connect devices directly with zero external router or internet:",
                    font=("Segoe UI", 10, "bold"),
                ).pack(anchor="w", pady=(0, 10))

                sections = [
                    (
                        "1. Windows Host (Instant Mobile Hotspot):",
                        "• Go to Windows Settings -> Network & Internet -> Mobile Hotspot.\n"
                        "• Toggle Mobile Hotspot to ON (no cellular/WAN required).\n"
                        "• Client computers connect directly to this Wi-Fi network.\n"
                        "• Default Host IP: typically 192.168.137.1 (or auto-discovered!).",
                    ),
                    (
                        "2. Linux Host (NetworkManager Hotspot):",
                        "• Run: nmcli dev wifi hotspot ifname wlan0 ssid SplitP2P password splitscreen123\n"
                        "• Peers connect to SSID 'SplitP2P' with password 'splitscreen123'.\n"
                        "• Default Host IP: typically 10.42.0.1.",
                    ),
                    (
                        "3. Direct Ethernet Cable / Link-Local:",
                        "• You can also link two laptops directly via an Ethernet cable with auto IP.",
                    ),
                ]
                for heading, text in sections:
                    ttk.Label(body, text=heading, font=("Segoe UI", 9, "bold")).pack(
                        anchor="w", pady=(6, 2)
                    )
                    ttk.Label(body, text=text, justify="left").pack(
                        anchor="w", padx=(12, 0)
                    )

                ttk.Button(body, text="Close [ESC]", command=dlg.destroy).pack(
                    pady=(14, 0), ipadx=12
                )
                dlg.bind("<Escape>", lambda _e: dlg.destroy())

            ttk.Button(
                main_frame,
                text="Wi-Fi Direct / Hotspot Setup [H]",
                command=open_wifi_help,
            ).pack(pady=(12, 0), ipadx=12)

            root.bind("<h>", open_wifi_help)
            root.bind("<H>", open_wifi_help)

            def on_close():
                action["mode"] = "QUIT"
                root.destroy()

            root.protocol("WM_DELETE_WINDOW", on_close)
            root.mainloop()

            if action["mode"] == "HOST":
                self.start_host()
            elif action["mode"] == "CLIENT":
                self.start_client(action["ip"])
            else:
                return

    def start_host(self):
        """Initializes and runs Host Monitor mode."""
        self.state = "HOST"
        self.host_server = HostServer(force_demo=self.force_demo, split_mode=self.selected_split_mode)
        self.host_server.broadcast_fullscreen = self.default_broadcast_fullscreen
        self.host_server.start()
        self._init_pygame("SplitScreenP2P - Host Monitor [ACTIVE]")
        self.run_host_monitor()

    def run_host_monitor(self):
        """Renders host view with quadrant overlays and connection statistics."""
        running = True
        pygame.display.set_caption("SplitScreenP2P - Host Monitor [ACTIVE]")

        while running and self.state == "HOST":
            btn_toggle_rect = pygame.Rect(self.screen_w - 325, 14, 310, 32)

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                    break
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        running = False
                        break
                    elif event.key == pygame.K_f:
                        self.host_server.toggle_fullscreen_broadcast()
                    elif event.key == pygame.K_TAB:
                        self.hud_visible = not self.hud_visible
                elif event.type == pygame.MOUSEBUTTONDOWN:
                    if btn_toggle_rect.collidepoint(event.pos):
                        self.host_server.toggle_fullscreen_broadcast()
                elif event.type == pygame.VIDEORESIZE:
                    self.screen_w, self.screen_h = event.w, event.h
                    self.screen = pygame.display.set_mode((self.screen_w, self.screen_h), pygame.RESIZABLE)

            frame = self.host_server.latest_full_frame
            if frame is not None:
                # Frame is BGR, convert to RGB for Pygame surface
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                fh, fw = rgb.shape[:2]
                surf = pygame.image.frombuffer(rgb.data, (fw, fh), "RGB")
                surf_scaled = pygame.transform.smoothscale(surf, (self.screen_w, self.screen_h))
                self.screen.blit(surf_scaled, (0, 0))

                # Draw Overlay Quadrant Badges
                hw, hh = self.screen_w // 2, self.screen_h // 2
                slots_info = [
                    (1, "Player 1 (Host)", (0, 0), (0, 160, 255)),
                    (2, "Player 2 (Client)", (hw, 0), (255, 60, 60)),
                    (3, "Player 3 (Client)", (0, hh), (60, 220, 80)),
                    (4, "Player 4 (Client)", (hw, hh), (255, 220, 50))
                ]

                for s_id, s_lbl, (ox, oy), s_color in slots_info:
                    status = "CONNECTED" if (s_id == 1 or s_id in self.host_server.peers) else "WAITING"
                    # Draw subtle quadrant border
                    pygame.draw.rect(self.screen, s_color, (ox, oy, hw, hh), width=2)
                    # Badge
                    badge_rect = pygame.Rect(ox + 10, oy + 10, 240, 32)
                    pygame.draw.rect(self.screen, (15, 20, 30, 200), badge_rect, border_radius=4)
                    badge_txt = self.font_small.render(f"[{status}] {s_lbl}", True, s_color)
                    self.screen.blit(badge_txt, (ox + 16, oy + 15))

            if self.hud_visible:
                # Top Header HUD
                hud_rect = pygame.Rect(10, 10, self.screen_w - 20, 40)
                pygame.draw.rect(self.screen, (10, 15, 25, 220), hud_rect, border_radius=6)
                hud_text = self.font_mono.render(
                    f"HOST ACTIVE | FPS: {self.host_server.fps_meter:.0f} | "
                    f"Peers: {len(self.host_server.peers)}/3 | "
                    f"[TAB: Hide | ESC: Exit]",
                    True, (0, 230, 180)
                )
                self.screen.blit(hud_text, (20, 22))

                # Fullscreen Broadcast Toggle Button
                is_full = self.host_server.broadcast_fullscreen
                btn_color = (235, 110, 0) if is_full else (0, 150, 100)
                pygame.draw.rect(self.screen, btn_color, btn_toggle_rect, border_radius=6)
                btn_label = "[F] FULLSCREEN BROADCAST: ON" if is_full else "[F] SPLIT-SCREEN ACTIVE"
                btn_surf = self.font_mono.render(btn_label, True, (255, 255, 255))
                self.screen.blit(btn_surf, (btn_toggle_rect.x + 12, btn_toggle_rect.y + 7))

                if is_full:
                    # Alert Banner
                    alert_rect = pygame.Rect(self.screen_w // 2 - 260, 56, 520, 28)
                    pygame.draw.rect(self.screen, (210, 40, 0, 230), alert_rect, border_radius=4)
                    alert_txt = self.font_small.render("FULLSCREEN BROADCAST: All clients see FULL display", True, (255, 255, 255))
                    self.screen.blit(alert_txt, (self.screen_w // 2 - 210, 60))

            pygame.display.flip()
            self.clock.tick(60)

        if self.host_server:
            self.host_server.stop()
            self.host_server = None

    def start_client(self, host_ip: Optional[str]):
        """Initializes and runs Client Viewport mode."""
        self.state = "CLIENT"
        self.stream_client = StreamClient(host_ip=host_ip)
        connected = self.stream_client.connect()
        if not connected:
            print("[Client] Connection failed; returning to launcher.")
            self.state = "LAUNCHER"
            return
        self._init_pygame("SplitScreenP2P - Client Viewport")
        self.run_client_viewport()

    def run_client_viewport(self):
        """Renders client viewport containing ONLY the cropped quadrant."""
        running = True
        slot = self.stream_client.slot_id
        pygame.display.set_caption(f"SplitScreenP2P - Player {slot} Viewport [ANTI-PEEKING ACTIVE]")

        while running and self.state == "CLIENT":
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                    break
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        running = False
                        break
                    elif event.key == pygame.K_F11:
                        self.fullscreen = not self.fullscreen
                        flags = pygame.FULLSCREEN if self.fullscreen else pygame.RESIZABLE
                        self.screen = pygame.display.set_mode((self.screen_w, self.screen_h), flags)
                    elif event.key == pygame.K_TAB:
                        self.hud_visible = not self.hud_visible
                elif event.type == pygame.VIDEORESIZE:
                    if not self.fullscreen:
                        self.screen_w, self.screen_h = event.w, event.h
                        self.screen = pygame.display.set_mode((self.screen_w, self.screen_h), pygame.RESIZABLE)

            frame = self.stream_client.latest_frame
            if frame is not None:
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                fh, fw = rgb.shape[:2]
                surf = pygame.image.frombuffer(rgb.data, (fw, fh), "RGB")
                surf_scaled = pygame.transform.smoothscale(surf, (self.screen_w, self.screen_h))
                self.screen.blit(surf_scaled, (0, 0))
            else:
                self.screen.fill((10, 14, 22))
                waiting_txt = self.font_large.render("Waiting for Host Video Stream...", True, (200, 200, 200))
                self.screen.blit(waiting_txt, (self.screen_w // 2 - 200, self.screen_h // 2 - 20))

            if self.hud_visible:
                # Client Stats HUD
                hud_rect = pygame.Rect(10, 10, self.screen_w - 20, 36)
                pygame.draw.rect(self.screen, (10, 15, 25, 210), hud_rect, border_radius=6)
                stats = self.stream_client.stats
                hud_text = self.font_mono.render(
                    f"PLAYER {slot} | Stream FPS: {stats.get('fps', 0)} | "
                    f"Decode: {stats.get('decode_ms', 0):.1f}ms | Latency: {stats.get('latency_ms', 0):.1f}ms | "
                    f"Anti-Peeking: ACTIVE | [F11: Fullscreen | TAB: HUD]",
                    True, (0, 240, 255)
                )
                self.screen.blit(hud_text, (20, 18))

            pygame.display.flip()
            self.clock.tick(60)

        if self.stream_client:
            self.stream_client.stop()
            self.stream_client = None


def run_app():
    """Main UI entrypoint."""
    ui = AppUI()
    ui.run_launcher()
    pygame.quit()
