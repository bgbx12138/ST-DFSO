package Navigation.Navigation3D;

import Navigation.model.GridPoint;
import Navigation.model.GridRouteGraph;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;

/** Local route proposal in physical distance, with fixed endpoints and a tapered displacement. */
final class SpacingWindow {
    private static final int MAX_SIDE_SEGMENTS = 4;
    private static final double EPS = 1e-9;
    private final GridRouteGraph graph;

    SpacingWindow(GridRouteGraph graph) { this.graph = graph; }

    List<GridPoint> propose(List<GridPoint> parent, int k, GridPoint requested, double limit) {
        if (k <= 0 || k >= parent.size()-1) return null;
        GridPoint centre = parent.get(k);
        double spacing = (distance(parent,k,k-1) + distance(parent,k,k+1)) / 2;
        double shift = graph.edgeDistanceNm(centre,requested);
        if (shift < EPS || spacing < EPS) return null;

        int left = k-1, right = k+1;
        GridPoint target = requested;
        if (shift > spacing + EPS) {
            left = supportEnd(parent,k,-1,2*shift);
            right = supportEnd(parent,k,1,2*shift);
        }
        double before = arc(parent,left,k);
        double after = arc(parent,k,right);
        if (shift > spacing + EPS) {
            double cap = Math.min(before,after)/2;
            if (shift > cap + EPS) {
                double fraction = cap/shift;
                target = new GridPoint(centre.i + (int)((requested.i-centre.i)*fraction),
                                       centre.j + (int)((requested.j-centre.j)*fraction));
            }
            if (centre.equals(target)) return null;
            double actual = graph.edgeDistanceNm(centre,target);
            if (actual <= spacing + EPS) { left=k-1; right=k+1; }
        }
        List<GridPoint> child = new ArrayList<>(parent);
        child.set(k,target);
        for (int side : new int[]{-1,1}) {
            int end = side<0 ? left : right;
            double span = side<0 ? before : after;
            double travelled = 0;
            for (int i=k+side; i!=end; i+=side) {
                travelled += distance(parent,i-side,i);
                double weight = 1-travelled/span;
                GridPoint old = parent.get(i);
                child.set(i,new GridPoint(old.i+(int)Math.round((target.i-centre.i)*weight),
                                          old.j+(int)Math.round((target.j-centre.j)*weight)));
            }
        }
        if (new HashSet<>(child).size()!=child.size()
                || !graph.validate(child,parent.get(0),parent.get(parent.size()-1),limit).valid) return null;
        int changed=0;
        for (int i=left+1;i<right;i++) if (!child.get(i).equals(parent.get(i))) changed++;
        if (changed==1 && graph.edgeDistanceNm(centre,target)>spacing+EPS) return null;
        for (int i=Math.max(1,left); i<=Math.min(right,parent.size()-2); i++) {
            double turn=turnCosine(child,i);
            if (turn < -EPS && turn < turnCosine(parent,i)-EPS) return null;
        }
        return child;
    }

    private int supportEnd(List<GridPoint> route,int start,int step,double desired) {
        int i=start;
        double length=0;
        while (i+step>=0 && i+step<route.size() && Math.abs(i-start)<MAX_SIDE_SEGMENTS && length<desired) {
            length+=distance(route,i,i+step);
            i+=step;
        }
        return i;
    }
    private double arc(List<GridPoint> r,int from,int to) {
        double sum=0;
        for (int i=from+1;i<=to;i++) sum+=distance(r,i-1,i);
        return sum;
    }
    private double distance(List<GridPoint> r,int a,int b) { return graph.edgeDistanceNm(r.get(a),r.get(b)); }
    private double turnCosine(List<GridPoint> r,int i) {
        double a=distance(r,i-1,i), b=distance(r,i,i+1), c=distance(r,i-1,i+1);
        return (c*c-a*a-b*b)/(2*a*b);
    }
}
