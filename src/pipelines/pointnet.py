"""
pipeline/pointnet.py
====================
PointNet v2.1 inference wrapper — Prisha's encoder.

At runtime this module:
1. Loads the trained encoder weights from
   backend/trained_models/pointnet_v2_1_encoder_best.pth
2. Converts an STL point cloud to patches
3. Returns a 128-dim feature vector

Architecture: MaskedSkullEncoder (Point-MAE style)
    N_POINTS  = 1024
    N_PATCHES = 64
    PATCH_SIZE = 16
    LATENT_DIM = 128

Status
------
This module is ready to use once Prisha shares:
    pointnet_v2_1_encoder_best.pth  (the trained weights file)

Drop that file into backend/trained_models/ and the
pipeline will automatically use PointNet features in fusion.
If the weights file is missing, extract_pointnet_features()
returns None and the pipeline continues without PointNet.
"""

from __future__ import annotations
from pathlib import Path
import numpy as np

# ── Constants (must match pointnet_v2_1.py training config) ──
N_POINTS   = 1024
N_PATCHES  = 64
PATCH_SIZE = N_POINTS // N_PATCHES   # 16
LATENT_DIM = 128

_encoder = None   # cached after first load


def _get_encoder(weights_path: str):
    """Load encoder once and cache it."""
    global _encoder
    if _encoder is not None:
        return _encoder

    import torch
    import torch.nn as nn

    # ── Model architecture (copy from pointnet_v2_1.py) ──────

    class PatchEncoder(nn.Module):
        def __init__(self, patch_size=PATCH_SIZE, out_dim=256):
            super().__init__()
            self.net = nn.Sequential(
                nn.Linear(patch_size * 3, 128), nn.BatchNorm1d(128), nn.ReLU(),
                nn.Linear(128, 256),            nn.BatchNorm1d(256), nn.ReLU(),
                nn.Linear(256, out_dim),
            )
        def forward(self, patches):
            B, P, S, _ = patches.shape
            x = patches.reshape(B * P, S * 3)
            x = self.net(x)
            return x.reshape(B, P, -1)

    class MaskedSkullEncoder(nn.Module):
        def __init__(self, n_patches=N_PATCHES, patch_size=PATCH_SIZE,
                     latent_dim=LATENT_DIM):
            super().__init__()
            self.patch_embed = PatchEncoder(patch_size, out_dim=256)
            self.pos_embed   = nn.Linear(3, 256)
            self.mask_token  = nn.Parameter(torch.zeros(1, 1, 256))
            encoder_layer    = nn.TransformerEncoderLayer(
                d_model=256, nhead=4, dim_feedforward=512,
                dropout=0.1, batch_first=True,
            )
            self.transformer = nn.TransformerEncoder(encoder_layer, num_layers=4)
            self.proj        = nn.Linear(256, latent_dim)

        def forward(self, visible_patches, visible_centers, masked_centers=None):
            B = visible_patches.size(0)
            x   = self.patch_embed(visible_patches)
            pos = self.pos_embed(visible_centers)
            x   = x + pos

            if masked_centers is not None:
                mask_pos    = self.pos_embed(masked_centers)
                mask_tokens = self.mask_token.expand(
                    B, masked_centers.size(1), -1
                ) + mask_pos
                x = torch.cat([x, mask_tokens], dim=1)

            x      = self.transformer(x)
            latent = x.max(dim=1).values
            return self.proj(latent)

    # Load weights
    import torch
    device  = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    encoder = MaskedSkullEncoder().to(device)
    state   = torch.load(weights_path, map_location=device)
    encoder.load_state_dict(state)
    encoder.eval()
    _encoder = (encoder, device)
    return _encoder


def _points_to_patches(points: np.ndarray, n_patches: int, patch_size: int):
    """Farthest-point sample centers, assign nearest points to each patch."""
    import torch
    n = len(points)
    if n < n_patches * patch_size:
        idx = np.random.choice(n, n_patches * patch_size, replace=True)
        points = points[idx]

    # Random center selection (fast approximation for inference)
    center_idx = np.random.choice(len(points), n_patches, replace=False)
    centers    = points[center_idx]

    patches = []
    for c in centers:
        dists  = np.linalg.norm(points - c, axis=1)
        nn_idx = np.argsort(dists)[:patch_size]
        patch  = points[nn_idx] - c   # center-relative
        patches.append(patch)

    return np.array(patches), centers


def extract_pointnet_features(
    stl_path: str,
    weights_path: str = "backend/trained_models/pointnet_v2_1_encoder_best.pth",
) -> np.ndarray | None:
    """
    Load an STL file, downsample to N_POINTS, run through PointNet encoder.

    Parameters
    ----------
    stl_path      : path to the STL file (post-ICP aligned)
    weights_path  : path to encoder weights .pth file

    Returns
    -------
    np.ndarray of shape (128,)  — latent feature vector
    None if weights file missing or any error occurs
    """
    if not Path(weights_path).exists():
        print(f"[PointNet] Weights not found: {weights_path} — skipping PointNet features")
        return None

    try:
        import torch
        import open3d as o3d

        # Load and downsample STL to N_POINTS
        mesh = o3d.io.read_triangle_mesh(stl_path)
        pcd  = mesh.sample_points_uniformly(N_POINTS)
        pts  = np.asarray(pcd.points, dtype=np.float32)

        # Normalise to unit sphere
        pts -= pts.mean(axis=0)
        scale = np.max(np.linalg.norm(pts, axis=1))
        if scale > 0:
            pts /= scale

        # Convert to patches
        patches, centers = _points_to_patches(pts, N_PATCHES, PATCH_SIZE)

        encoder, device = _get_encoder(weights_path)

        vis_p = torch.tensor(patches, dtype=torch.float32).unsqueeze(0).to(device)
        vis_c = torch.tensor(centers, dtype=torch.float32).unsqueeze(0).to(device)

        with torch.no_grad():
            feat = encoder(vis_p, vis_c, masked_centers=None)

        return feat.cpu().numpy().squeeze()   # (128,)

    except Exception as e:
        print(f"[PointNet] Feature extraction failed: {e}")
        return None
