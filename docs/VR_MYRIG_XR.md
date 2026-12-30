# MyRig XR — CockpitPad Web in VR

CockpitPad Web **v0.4.3** works alongside [MyRig XR](https://github.com/felipemscarelli-blip/myrig-xr) in two ways. Use a physical tablet and a webcam to operate CockpitPad by touch, or display CockpitPad Web directly as a transparent floating overlay.

## Before you start

1. Close DCS and install [MyRig XR v0.12.0](https://github.com/felipemscarelli-blip/myrig-xr/releases/tag/v0.12.0) by following its installation instructions.
2. Start CockpitPad Web on your PC with `start_cockpitpad.bat` or `.venv\Scripts\python.exe run.py`.
3. Start DCS in VR with the MyRig XR control app open.

## Setup A — Physical Tablet + Webcam Passthrough (Recommended for Touch)

1. Connect your iPad or tablet to the same local network as your PC and open `http://<PC_LAN_IP>:8080/?cam=1`. Use the LAN address printed by CockpitPad Web; `127.0.0.1` on the tablet refers to the tablet itself.
2. Tap **CAM** in the top bar at any time to switch high-contrast mode on or off. This mode uses a pure black background, brighter text, and clearer borders to make the screen easier to read through a webcam. The choice is saved on that device. Open `/?cam=0` to turn it off through the URL.
3. In MyRig XR, add a panel and select **📷 Camera (webcam)…** from the window list. Choose your webcam. Close other programs that are using the same camera.
4. Start with **1280×720 · 60 fps**. If only a small part of the image is used for the tablet, choose **3840×2160 · 30 fps** for more detail, provided your camera supports it. Position the camera so the tablet fills as much of the image as possible while still showing your hands.
5. Click **Draw crop…** and draw a polygon around the iPad and the area used by your hands. Adjust **Soft edge** to blend the boundary into the cockpit. Only the area inside the polygon is shown in VR.
6. Move and resize the camera panel so it aligns with your physical tablet. If reflections make the screen hard to read, adjust the tablet's brightness or the camera angle.
7. Set **Show** to **When looking down** and choose the angle at which the camera should appear. Look down to see the tablet, then look back up to hide it.
8. Keep MyRig XR open in the background. Minimize it to the **system tray** so camera controls and custom HOTAS shortcuts continue to work while DCS has focus.

### HOTAS and keyboard shortcuts

In MyRig XR, click **Shortcuts...**, double-click the action you want, and press a key or a HOTAS/joystick button. Choose a button that does not conflict with a DCS control.

| Action | Use |
| --- | --- |
| **Enable / disable selected panel** (listed as **Enable/disable panel** in MyRig XR's README) | Select the camera panel, then press your assigned button to turn that panel on or off. |
| **Show while held** | Set the panel's **Show** option to **While holding the shortcut**. Hold the assigned button to see the camera and release it to hide it. |
| **Show / hide all** | Toggle all MyRig XR panels. The built-in keyboard shortcut is **Ctrl+F12**. |

You can combine **When looking down** and **While holding the shortcut** if you want both ways to show the camera. These controls are configured in MyRig XR; CockpitPad Web does not need a separate VR application.

## Setup B — Direct WebView2 Transparent Overlay

1. Start CockpitPad Web on the same PC as MyRig XR.
2. In MyRig XR, add a panel and select **🌐 Web page (address)…**.
3. Enter:

   ```text
   http://127.0.0.1:8080/?vr=1&bg=transparent
   ```

4. In the panel's appearance settings, enable **Use the window's own transparency** (enabled by default for web pages) and leave **Chroma key** off.
5. Set the page resolution, for example **768×1024**, and adjust **Zoom**, position, and size. The background is transparent, while the cards and buttons retain dark surfaces and clear borders for readability.

Other supported addresses:

| View | Address |
| --- | --- |
| Transparent VR kneeboard | `http://127.0.0.1:8080/?vr=1&bg=transparent` |
| Transparent main web app | `http://127.0.0.1:8080/?bg=transparent` |
| Transparent VR kneeboard with CAM contrast | `http://127.0.0.1:8080/?vr=1&bg=transparent&cam=1` |

Transparency applies only to URLs containing `bg=transparent`; it is not saved as a device preference. CAM mode is stored separately for each browser. The VR kneeboard hides the main top bar, so use `cam=1` or `cam=0` in its URL to control CAM mode there. If CockpitPad Web runs on a different port, replace `8080` with that port.

Keep MyRig XR open or minimized to the system tray while using web panels. Use **Show on monitor** in MyRig XR if you need to interact with the web page on your desktop.

For the OpenKneeboard setup, see [VR Kneeboard Mode](VR_OPENKNEEBOARD.md).
