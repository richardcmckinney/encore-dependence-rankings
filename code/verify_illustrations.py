#!/usr/bin/env python3
"""Reproduce finite arithmetic illustrations in the valuation analysis.

Uses Python's standard library only. These are mathematical examples, not
estimated coefficients, market prices, simulations, or empirical validation.
"""
import json
from fractions import Fraction as F
from pathlib import Path
import argparse

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,default=Path('mathematical_illustrations.json'))
    args=p.parse_args()
    # Symmetric stable feedback example: kappa_E=kappa_C=sigma_E=sigma_C=1,
    # chi=b=1/2. The exact covariance solves A P + P A' + I = 0.
    c=F(1,2)
    cross=c/(1-c*c)/2
    diagonal=F(1,2)+c*cross
    assert diagonal==F(2,3) and cross==F(1,3)
    assert -2*diagonal+2*c*cross+1==0
    assert -2*cross+2*c*diagonal==0
    aligned=2*diagonal+2*cross
    hedge=2*diagonal-2*cross
    # Independent equal-variance service-exposure example.
    concentrated=F(1)**2+F(0)**2
    dispersed=F(1,2)**2+F(1,2)**2
    result={
      'interpretation':'Exact rational arithmetic illustrations; no fitted financial quantities.',
      'stable_feedback':{'parameters':{'kappa_E':1,'kappa_C':1,'sigma_E':1,'sigma_C':1,'chi':.5,'b':.5},
       'covariance_diagonal':str(diagonal),'covariance_off_diagonal':str(cross),
       'aligned_loading_variance':str(aligned),'opposite_loading_variance':str(hedge),
       'uncoupled_variance_for_either_loading':1,'lyapunov_residual':'exact zero'},
      'independent_exposure':{'concentrated_sum_squares':str(concentrated),
       'dispersed_sum_squares':str(dispersed),'variance_ratio':str(concentrated/dispersed)}
    }
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_bytes((json.dumps(result,indent=2)+'\n').encode('utf-8'))

if __name__=='__main__':
    main()
