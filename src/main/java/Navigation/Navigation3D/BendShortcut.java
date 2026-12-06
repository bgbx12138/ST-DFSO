package Navigation.Navigation3D;

import Navigation.model.GridPoint;
import Navigation.model.GridRouteGraph;
import java.util.*;

final class BendShortcut {
    static final class Window {
        final int from, to;
        final double gain;
        Window(int from,int to,double gain) { this.from=from; this.to=to; this.gain=gain; }
    }
    static final class Proposal {
        final List<GridPoint> route;
        final List<Window> windows;
        Proposal(List<GridPoint> p,List<Window> w) { route=p; windows=w; }
    }
    private final GridRouteGraph graph;
    private final double limit;
    BendShortcut(GridRouteGraph g,double budget) { graph=g; limit=budget; }
    private double turn(List<GridPoint> r,int a,int b,int c) {
        double x=graph.edgeDistanceNm(r.get(a),r.get(b)), y=graph.edgeDistanceNm(r.get(b),r.get(c));
        double z=graph.edgeDistanceNm(r.get(a),r.get(c));
        return (z*z-x*x-y*y)/(2*x*y);
    }
    List<Window> options(List<GridPoint> p) {
        List<Window> windows=new ArrayList<>();
        int maxLinks=(int)Math.ceil(graph.getMaxEdgeSpanCells());
        for(int a=0;a<p.size()-1;a++) {
            double arc=0,gridArc=0;
            for(int b=a+1;b<p.size() && b-a<=maxLinks;b++) {
                GridPoint s=p.get(b-1), t=p.get(b);
                arc+=graph.edgeDistanceNm(s,t); gridArc+=Math.hypot(s.i-t.i,s.j-t.j);
                if (b-a<3 || gridArc/(b-a)>graph.getMaxEdgeSpanCells()/2 || !graph.isValidEdge(p.get(a),t)) continue;
                double gain=arc-graph.edgeDistanceNm(p.get(a),t);
                if (gain<=1e-8*Math.max(arc,1.0)) continue;
                if (a>0 && turn(p,a-1,a,b)<Math.min(0,turn(p,a-1,a,a+1))-1e-9) continue;
                if (b+1<p.size() && turn(p,a,b,b+1)<Math.min(0,turn(p,b-1,b,b+1))-1e-9) continue;
                windows.add(new Window(a,b,gain));
            }
        }
        windows.sort(Comparator.comparingDouble((Window w)->w.gain).reversed()
                .thenComparingInt(w->w.from).thenComparingInt(w->w.to));
        return windows;
    }
    private Proposal apply(List<GridPoint> parent,List<Window> windows) {
        boolean[] remove=new boolean[parent.size()];
        for(Window w:windows) for(int i=w.from+1;i<w.to;i++) remove[i]=true;
        List<GridPoint> result=new ArrayList<>();
        for(int i=0;i<parent.size();i++) if(!remove[i]) result.add(parent.get(i));
        return graph.validate(result,parent.get(0),parent.get(parent.size()-1),limit).valid
                ? new Proposal(result,windows) : null;
    }
    Proposal single(List<GridPoint> parent,Window w) {
        return apply(parent,Collections.singletonList(w));
    }
}
