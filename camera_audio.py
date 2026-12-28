"""Moves an Arch Forge camera path to music, using a FEATURE from the RyanOnTheInside node pack.

A feature is one value per frame: beats, loudness, pitch, MIDI and so on. Only its values are read, so the pack is
needed for its extractor nodes but not by this file. The result is an ordinary camera path.
"""
import json
import logging
import math

import numpy as np

from .camera_path import parse_camera_path


def feature_envelope(values, feature_fps, fps, count, release):
    """One value from 0 to 1 per video frame: quick to rise, slow to fall, and zero at both ends of the clip."""
    values = np.nan_to_num(np.asarray(values, dtype=np.float64))
    low, high = values.min(), values.max()
    if high - low < 1e-9:
        logging.warning("[Arch Forge] Audio Camera Motion: the feature never changes, so the camera is not affected.")
        return np.zeros(count)
    values = (values - low) / (high - low)
    envelope, level = np.zeros(count), 0.0
    fall = math.exp(-1.0 / (fps * release))
    for i in range(count):
        # Matched by time. The loudest value within the frame counts, so a beat one feature frame long is not lost.
        first = int(i / fps * feature_fps + 1e-6)
        last = max(first + 1, int((i + 1) / fps * feature_fps + 1e-6))
        level = max(values[first:last].max(initial=0.0), level * fall)
        envelope[i] = level
    envelope = np.convolve(np.pad(envelope, 1, mode="edge"), [0.25, 0.5, 0.25], mode="valid")
    # The opening frame keeps its exact view, and a looping clip joins without a jump.
    edge = np.minimum(np.arange(count), count - np.arange(count)) / max(1.0, 0.2 * fps)
    return envelope * np.clip(edge, 0.0, 1.0)


def move_to_music(path, envelope, push_in, speed):
    frames = np.array(path["frames"], dtype=np.float64)
    count = len(frames)
    if speed > 0 and count > 1:
        # Travel the same route in the same time, faster where the feature is high.
        route = np.concatenate([frames, frames[:1]]) if path.get("loop") else frames
        pace = 1.0 + speed * envelope
        travelled = np.concatenate([[0.0], np.cumsum(pace)])[:len(route)]
        at = travelled / travelled[-1] * (len(route) - 1)
        frames = np.stack([np.interp(at[:count], np.arange(len(route)), route[:, k]) for k in range(6)], axis=1)
    frames[:, :3] += (frames[:, 3:] - frames[:, :3]) * (push_in * envelope)[:, None]
    return {**path, "frames": np.round(frames, 5).tolist()}


class ArchForgeAudioCamera:
    """Add beats to a camera path: a push towards the building and a change of pace."""

    CATEGORY = "ArchForge/3D"
    FUNCTION = "apply"
    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("camera_path",)

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "camera_path": ("STRING", {"forceInput": True}),
                "feature": ("FEATURE", {"tooltip": "From a RyanOnTheInside extractor, such as Rhythm Feature "
                                                   "Extractor with beat_locations."}),
                "push_in": ("FLOAT", {"default": 0.06, "min": 0.0, "max": 0.5, "step": 0.01,
                                      "tooltip": "How far each beat moves the camera in. 0.06 is 6% of the way."}),
                "speed": ("FLOAT", {"default": 1.0, "min": 0.0, "max": 5.0, "step": 0.1,
                                    "tooltip": "Extra speed on the beats; 1 doubles it. The route and the length of "
                                               "the clip stay the same."}),
                "release": ("FLOAT", {"default": 0.2, "min": 0.05, "max": 2.0, "step": 0.05,
                                      "tooltip": "Seconds each beat takes to fade. Longer is smoother."}),
            },
        }

    def apply(self, camera_path, feature, push_in, speed, release):
        path = parse_camera_path(camera_path)
        values = [float(feature.get_value_at_frame(i)) for i in range(int(feature.frame_count))]
        if not values:
            raise ValueError("The feature is empty. Set frame_count to 0 on the extractor to cover the whole track.")
        envelope = feature_envelope(values, float(feature.frame_rate), path["fps"], len(path["frames"]), release)
        return (json.dumps(move_to_music(path, envelope, push_in, speed), separators=(",", ":")),)


NODE_CLASS_MAPPINGS = {"ArchForgeAudioCamera": ArchForgeAudioCamera}
NODE_DISPLAY_NAME_MAPPINGS = {"ArchForgeAudioCamera": "Arch Forge Audio Camera Motion (3D)"}
