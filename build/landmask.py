import numpy as np
from scipy.ndimage import label,binary_opening
def land_mask():
    """land on the z14 grid; the elevation data carries a thin positive skirt over the sea"""
    D=np.load('data/dem14.npy')>.35
    L,n=label(D);c=np.bincount(L.ravel());return (c[L]>12)&(L>0)
