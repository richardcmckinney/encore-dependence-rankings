"""Verify the manuscript's finite finance examples and comparison formulas."""
from fractions import Fraction as F
import json
import math
import numpy as np


def close(actual, expected):
    np.testing.assert_allclose(actual, expected, atol=1e-10, rtol=1e-10)


def ce(values, probabilities, a):
    values = np.asarray(values)
    return -math.log(np.asarray(probabilities) @ np.exp(-a * values)) / a


def marginal_example():
    means, portfolios = np.array([1., 11., 0.]), np.array([0., 1., 2.])
    close(np.mean(means * portfolios) - means.mean() * portfolios.mean(), -1/3)
    for a in [0.03, 0.2, math.log(4/3), 0.46, math.log(2), 2]:
        weights = np.exp(-a * portfolios)
        value = means.mean() - weights @ means / weights.sum()
        q = math.exp(-a)
        close(value, (1-q) * (3-4*q) / (1+q+q*q))
    q = F(1,2)
    exact = F(4) - (1+11*q)/(1+q+q*q)
    assert exact == F(2,7)
    return {"exact_at_log_2":str(exact), "positive_above":math.log(4/3)}


def metric_interval(x, y, metric, m, M):
    c, h = (m+M)/2, (M-m)/2
    center = c * (x @ metric @ y)
    width = h * math.sqrt((x @ metric @ x) * (y @ metric @ y))
    return np.array([center-width, center+width])


def extremal_covariances(x, y, m, M):
    S = (np.outer(x,y)+np.outer(y,x))/2
    eigenvalues, eigenvectors = np.linalg.eigh(S)
    first = np.where(eigenvalues > 0, m, M)
    second = np.where(eigenvalues > 0, M, m)
    return [(eigenvectors * diagonal) @ eigenvectors.T for diagonal in (first, second)]


def check():
    results = {}
    p=np.array([.5,.5])
    high, low = np.array([10.,10.]), np.array([.5,1.5])
    close([high.var(),low.var()],[0,.25])
    for a in [0.1, 0.7, 1, 2]:
        close([high.mean()-ce(high,p,a),low.mean()-ce(low,p,a)], [0,math.log(math.cosh(a/2))/a])
    X = np.array([0.,2.])
    realized = np.outer(low,X)
    close(realized.var(), realized.var(axis=1).mean()+realized.mean(axis=1).var())
    results["one_service_mapping_variances"]=[0,.25]
    results["three_mapping_marginal_sign"]=marginal_example()
    skew=np.array([-2.,.5])
    ps=np.array([.2,.8])
    close([ps@skew, ps@(skew**2)],[0,1])
    matches=[-ce([-1,1],p,1),-ce(skew,ps,1)]
    close(matches,[.4337808304830271,.6744921258041291])
    results["matched_variance_discounts"]=matches
    A=np.array([[2.,2.],[1.,2.]])
    x,y=A[0]-A[1],A[0]+A[1]
    E=np.eye(2)
    for M, reference in [(1,[3,3]),(3,[1,11]),(4,[0,15]),(5,[-1,19])]:
        extremizers=extremal_covariances(x,y,1,M)
        close([x @ Om @ y for Om in extremizers],reference)
        close(metric_interval(x,y,E,1,M),reference)
    variances=metric_interval(x,y,E,1,5)
    close(10-variances[::-1]/2,[.5,10.5])
    results["standalone_intervals"]={"M=1":[3,3],"M=3":[1,11],"M=4":[0,15],"M=5":[-1,19],"M=5_total_gap":[.5,10.5]}
    signed=np.array([[1.,-.75],[-.75,1.]])
    j,k=np.array([1.,1.]),np.array([1.,0.])
    close([j@E@j,k@E@k,j@signed@j,k@signed@k],[2,1,.5,1])
    G=np.array([[2.,.3],[.3,1.]])
    B=np.array([[3.,.5],[-.1,1.4]])
    xt,yt=np.linalg.solve(B.T,x),np.linalg.solve(B.T,y)
    close(metric_interval(x,y,G,.2,3), metric_interval(xt,yt,B@G@B.T,.2,3))
    for J,Om in [(A,G),(E,signed)]:
        S=J@Om@J.T
        b=np.array([10.,4.])
        for a in [.1,1.,1.5]:
            Q=lambda w: w@b-a*(w@S@w)/2
            for w in [np.array([0.,0.]),np.array([.2,-.4]),np.array([1.4,3.])]:
                for d in [-.7,.8,2.]:
                    e=np.array([d,0.])
                    close(Q(w+e)-Q(w),d*(b[0]-a*(S@w)[0])-a*d*d*S[0,0]/2)
                u,z=np.array([1.,-.5]),np.array([.8,1.])
                for s,t in [(.2,.4),(-.5,1.),(1.2,-1.)]:
                    close((Q(w+s*u+t*z)-Q(w+s*u)-Q(w+t*z)+Q(w))/(s*t),-a*u@S@z)
                m_x,m_y=J[0]-J[1],J.T@w
                m_bounds=metric_interval(m_x,m_y,E,.2,3)
                extremes=extremal_covariances(m_x,m_y,.2,3)
                marginals=[(b-a*J@Omega@J.T@w) for Omega in extremes]
                close(sorted(v[0]-v[1] for v in marginals),(b[0]-b[1])-a*m_bounds[::-1])
    H=np.array([1.,-2.])
    w=np.array([1.,1.])
    post=E-np.outer(H,H)/(H@H+1)
    close([w@(E-post)@w/2,(post@w)[0]],[1/12,7/6])
    for observed_y in [-2.,0.,1.]:
        prior=b=np.array([2.,3.])
        b_post=b+H*observed_y/(H@H+1)
        close(w@b_post-w@post@w/2-(w@prior-w@E@w/2), w@(b_post-prior)+w@(E-post)@w/2)
    results["scalar_signal"]={"portfolio_discount_reduction_per_a":"1/12","first_marginal_discount_per_a_after":"7/6"}
    results["other_verified_identities"]=["total variance", "standardized metric under a change of factor coordinates", "finite trade and marginal total-value intervals", "quadratic contrast invariance", "posterior mean and total value", "positive-definite correlation reversal"]
    return results


if __name__=="__main__":
    print(json.dumps(check(),indent=2))
