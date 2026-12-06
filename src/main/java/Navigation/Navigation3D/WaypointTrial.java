package Navigation.Navigation3D;

import Navigation.Navigation3D.fsa.*;
import Navigation.Navigation3D.Normalization.ObjectiveWeights;
import Navigation.model.GridPoint;
import java.util.*;

final class WaypointTrial {
    private static final int[][] DIRECTIONS={{0,1},{1,1},{1,0},{1,-1},{0,-1},{-1,-1},{-1,0},{-1,1}};

    static final class Metrics {
        final double hours,energy,exposure,distance,composite;
        Metrics(double h,double e,double r,double l,double c){hours=h;energy=e;exposure=r;distance=l;composite=c;}
        Metrics plus(double factor,Metrics m){return new Metrics(hours+factor*m.hours,energy+factor*m.energy,exposure+factor*m.exposure,distance+factor*m.distance,composite+factor*m.composite);}
        static Metrics edge(EdgeSampler.EdgeResult e,double risk,double normalizedTime,double normalizedFuel,ObjectiveWeights w) {
            return new Metrics(e.timeHours,e.fuelEnergyJ,risk,e.distanceNm,w.safety*risk+(w.time*normalizedTime+w.fuel*normalizedFuel)*e.distanceNm);
        }
        double cost(String goal) {
            switch(goal) {
                case "TIME": return hours;
                case "FUEL": return energy;
                case "SAFETY_DENSITY": return exposure/distance;
                case "SAFETY_EXPOSURE": return exposure;
                case "COMPOSITE": return composite;
                default: throw new IllegalArgumentException("Unknown routing objective "+goal);
            }
        }
    }
    static final class Pick {
        final List<GridPoint> route;
        final double estimate;
        final int index;
        Pick(List<GridPoint> r,double e,int k){route=r;estimate=e;index=k;}
    }
    static Metrics edge(FsaContext ctx, MotionSeed seed,GridPoint a,GridPoint b,double time,boolean motion) {
        seed.startWaypointEdge(motion);
        EdgeSampler.EdgeResult e;
        try { e=ResearchResponsePort.sample(ctx,a.i,a.j,b.i,b.j,time,new EdgeSampler.NeedComponents(true,true,false),true); }
        finally {seed.endWaypointEdge();}
        if(!e.valid || !Double.isFinite(seed.localRisk)) return null;
        int dir=FsaContext.nearestBearingIndex(ctx.bearingOf(a.i,a.j,b.i,b.j));
        boolean cc="COMPOSITE".equals(System.getProperty("pilot.waypointGoal"));
        return Metrics.edge(e,seed.localRisk,cc?ctx.timeNormalizer.normalize(e.timeHours,e.distanceNm,dir):0,cc?ctx.fuelNormalizer.normalize(e.fuelEnergyJ,e.distanceNm,dir):0,seed.weights);
    }
    static Pick choose(List<GridPoint> route,MotionSeed seed,FsaContext ctx,double limit,double seedCost) {
        return choose(route,seed,ctx,limit,seedCost,-1);
    }
    static Pick choose(List<GridPoint> route,MotionSeed seed,FsaContext ctx,double limit,double seedCost,int previousIndex) {
        String goal=Objects.requireNonNull(System.getProperty("pilot.waypointGoal"));
        boolean motion=!goal.equals("TIME") && !goal.equals("FUEL");
        Metrics total=new Metrics(0,0,0,0,0);
        for(Metrics m:seed.waypointMetrics) total=total.plus(1,m);
        double reference=total.cost(goal);
        if(Math.abs(reference-seedCost)>1e-8*Math.max(1,Math.abs(seedCost)))throw new IllegalStateException("Inconsistent seed "+reference+" "+seedCost);
        double best=reference;Pick pick=null;int checked=0;
        SpacingWindow windows=new SpacingWindow(ctx.routeGraph);
        long started=System.nanoTime();
        for(int k=1;k+1<route.size();k++) {
            if(k==previousIndex)continue;
            GridPoint a=route.get(k-1),p=route.get(k),b=route.get(k+1);
            double shorter=Math.min(Math.hypot(a.i-p.i,a.j-p.j),Math.hypot(b.i-p.i,b.j-p.j));
            Set<GridPoint> tried=new HashSet<>();
            Metrics retained=total.plus(-1,seed.waypointMetrics[k-1]).plus(-1,seed.waypointMetrics[k]);
            for(double radius:new double[]{1,Math.max(1.,shorter/2.)}) for(int[] d:DIRECTIONS) {
                if(ctx.searchWorkLedger.shouldStopSearch())return null;
                double scale=radius/Math.hypot(d[0],d[1]);
                GridPoint q=new GridPoint(p.i+d[0]*(int)Math.round(scale),p.j+d[1]*(int)Math.round(scale));
                if(!tried.add(q) || q.equals(p) || !ctx.inBounds(q.i,q.j) || !ctx.routeGraph.isValidEdge(a,q) || !ctx.routeGraph.isValidEdge(q,b))continue;
                List<GridPoint> path=windows.propose(route,k,q,limit);
                if(path==null || !path.get(k).equals(q))continue;
                boolean single=true;
                for(int j=0;j<path.size();j++)if(j!=k && !path.get(j).equals(route.get(j))){single=false;break;}
                if(!single)continue;
                double start=seed.entryTimeAt(k-1);
                Metrics left=edge(ctx,seed,a,q,start,motion);
                if(left==null)continue;
                Metrics right=edge(ctx,seed,q,b,start+left.hours,motion);
                if(right==null)continue;
                double estimate=retained.plus(1,left).plus(1,right).cost(goal);
                checked++;
                if(estimate<best-1e-12*Math.max(1,Math.abs(best))) {best=estimate;pick=new Pick(path,estimate,k);}
            }
        }
        System.out.printf(Locale.ROOT,"%s checked=%d index=%d seed=%.17g estimated=%.17g ns=%d%n",previousIndex<0?"WAYPOINT_SCREEN":"FOLLOW_SCREEN",checked,pick==null?-1:pick.index,reference,best,System.nanoTime()-started);
        return pick;
    }
}