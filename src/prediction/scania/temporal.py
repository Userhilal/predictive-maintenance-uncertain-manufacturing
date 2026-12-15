"""Causal transforms shared between development and standalone inference."""
import numpy as np


def summary(x, times, prev, rows):
    # Final four readouts, truncated at the start of the vehicle.
    last = x[rows]
    p = prev[rows]
    before = x[np.maximum(p,0)]
    delta = last - before
    delta[p < 0] = np.nan
    gap = np.where(p < 0, np.nan, times[rows] - times[np.maximum(p,0)])
    first = rows
    for _ in range(3):
        first = np.where(prev[first] < 0, first, prev[first])
    elapsed = times[rows] - times[first]
    trend = (last-x[first])/np.where(elapsed > 0, elapsed, np.nan)[:,None]
    return np.column_stack((last,delta,trend,gap,elapsed,np.isnan(last).sum(1),
                            (delta < 0).sum(1),np.isfinite(delta).sum(1)))


def scaling(x):
    # Parallel sums over small chunks, ignoring missing cells.
    total = np.zeros(x.shape[1])
    count = np.zeros_like(total)
    ss = np.zeros_like(total)
    for i in range(0,len(x),8192):
        chunk = x[i:i+8192]
        total += np.nansum(chunk,axis=0)
        count += np.isfinite(chunk).sum(0)
    if np.any(count == 0):
        raise ValueError('Missing sensor')
    mean = total/count
    for i in range(0,len(x),8192):
        ss += np.nansum((x[i:i+8192]-mean)**2,axis=0)
    if not np.all(ss > 0):
        raise ValueError('No variance')
    return mean,np.sqrt(ss/count)


def encode(x, mean, std):
    z = (x-mean)/std
    missing = np.isnan(x)
    z[missing] = 0
    if not np.isfinite(z).all():
        raise ValueError('Invalid input')
    return np.column_stack((z,missing))
