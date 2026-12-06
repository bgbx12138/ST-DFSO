package Navigation.Navigation3D;

import Navigation.Navigation3D.fsa.*;
import Navigation.model.GridPoint;
import java.util.*;

public final class MotionSeed {
    private static MotionSeed initial,collecting,screening;
    private final List<GridPoint> route;
    private final double[] distance, exposure, entryTime;
    private final DirectionModel model=new DirectionModel();
    private final Map<DirectionModel.Input,Integer> queryIds=new LinkedHashMap<>();
    private final ArrayList<Double> queryValues=new ArrayList<>();
    private final Map<BendShortcut.Window, Double> ranked = new LinkedHashMap<>();
    final WaypointTrial.Metrics[] waypointMetrics;
    Navigation.Navigation3D.Normalization.ObjectiveWeights weights;
    private final Map<DirectionModel.Input,Double> localEstimates=new HashMap<>();
    private boolean local;
    double localRisk;
    double entryTimeAt(int i){return entryTime[i];}
    void startWaypointEdge(boolean sampleMotion){localRisk=0;local=sampleMotion;if(sampleMotion)screening=this;}
    void endWaypointEdge(){if(local)screening=null;local=false;}
    public void saveWaypointEdge(int k, EdgeSampler.EdgeResult e,double normalizedTime,double normalizedFuel,Navigation.Navigation3D.Normalization.ObjectiveWeights w){
        weights=w;waypointMetrics[k]=WaypointTrial.Metrics.edge(e,e.riskWeighted,normalizedTime,normalizedFuel,w);
    }
    void startLearningCandidate() {
        if(collecting!=null || screening!=null) throw new IllegalStateException("Overlapping response collection");
        collecting=this;
    }
    void finishLearningCandidate() {
        if(collecting!=this) throw new IllegalStateException("Wrong response collector");
        collecting=null;
    }
    WaypointTrial.Pick nextMove(List<GridPoint> parent,int excluded,FsaContext ctx,double maxLength,double paidCost) {
        String goal=Objects.requireNonNull(System.getProperty("pilot.waypointGoal"));
        boolean motion=!goal.equals("TIME") && !goal.equals("FUEL");
        MotionSeed updated=new MotionSeed(parent);
        updated.weights=weights;
        for(Map.Entry<DirectionModel.Input,Double> row:model.entries())updated.model.learn(row.getKey(),row.getValue());
        WaypointTrial.Metrics sum=new WaypointTrial.Metrics(0,0,0,0,0);
        double time=entryTimeAt(0);
        for(int k=0;k+1<parent.size();k++) {
            if(ctx.searchWorkLedger.shouldStopSearch())return null;
            updated.entryTime[k]=time;
            WaypointTrial.Metrics edge=WaypointTrial.edge(ctx,updated,parent.get(k),parent.get(k+1),time,motion);
            if(edge==null)return null;
            updated.waypointMetrics[k]=edge;
            sum=sum.plus(1,edge);
            time+=edge.hours;
        }
        double estimated=sum.cost(goal);
        if(!Double.isFinite(estimated))return null;
        System.out.printf(Locale.ROOT,"FOLLOW_PROFILE trained=%d estimate=%.17g paid=%.17g%n",model.entries().size(),estimated,paidCost);
        return WaypointTrial.choose(parent,updated,ctx,maxLength,estimated,excluded);
    }
    private int count;
    private boolean ready;
    private double totalL,totalR,windowR,windowL,bestGain;
    private StringBuilder trace;
    private MotionSeed(List<GridPoint> p) {
        waypointMetrics=new WaypointTrial.Metrics[p.size()-1];route=new ArrayList<>(p);distance=new double[p.size()-1];exposure=new double[distance.length];entryTime=new double[distance.length];
    }
    public static MotionSeed begin(List<GridPoint> p) {
        if(!"wave".equals(System.getProperty("pilot.regions")) || initial!=null)return null;
        initial=new MotionSeed(p);collecting=initial;return initial;
    }
    public static void observeSeed(double h,double t,double u,double heading,double from,double cost) {
        if(collecting!=null)collecting.model.learn(new DirectionModel.Input(h,t,u,heading,from),cost);
    }
    public void add(int k,double nm,double risk,double start) {
        if(k!=count || !(nm>0) || !Double.isFinite(risk+nm+start) || risk<0)throw new IllegalStateException("Invalid seed edge");
        distance[k]=nm;exposure[k]=risk;entryTime[k]=start;count++;totalR+=risk;totalL+=nm;
    }
    public void finish(boolean ok,double length,double risk) {
        collecting=null;
        if(!ok || count!=distance.length || model.entries().isEmpty() || Math.abs(length-totalL)>1e-8*Math.max(1,length) || Math.abs(risk-totalR)>1e-8*Math.max(1,risk))throw new IllegalStateException("Incomplete seed evidence");
        ready=true;
    }
    static MotionSeed forRoute(List<GridPoint> p) {
        if(initial==null || !initial.ready || !initial.route.equals(p))throw new IllegalStateException("Mismatched seed");
        return initial;
    }
    public static boolean scanning(){return screening!=null;}
    public static void observeChord(double nm,double h,double t,double u,double heading,double from) {
        MotionSeed s=screening;
        DirectionModel.Input q=new DirectionModel.Input(h,t,u,heading,from);
        if(s.local){s.localRisk+=nm*s.localEstimates.computeIfAbsent(q,s.model::estimate);return;}
        Integer id=s.queryIds.get(q);
        if(id==null){
            id=s.queryValues.size();s.queryIds.put(q,id);s.queryValues.add(s.model.estimate(q));
            System.out.println("WAVE_QUERY "+id+" "+h+" "+t+" "+u+" "+heading+" "+from);
        }
        s.windowR+=nm*s.queryValues.get(id);s.windowL+=nm;
        s.trace.append(id).append(':').append(nm).append(',');
    }
    BendShortcut.Window select(List<BendShortcut.Window> options,FsaContext ctx) {
        if(options.isEmpty())return null;
        if(ctx.searchWorkLedger==null)throw new IllegalStateException("Directional screening requires metered search context");
        for(Map.Entry<DirectionModel.Input,Double> row:model.entries()){
            DirectionModel.Input q=row.getKey();
            System.out.println("WAVE_TRAIN "+q.height+" "+q.period+" "+q.speed+" "+q.angle+" "+row.getValue());
        }
        BendShortcut.Window best=null;bestGain=0;
        for(BendShortcut.Window w:options){
            if(ctx.searchWorkLedger.shouldStopSearch())break;
            GridPoint a=route.get(w.from),b=route.get(w.to);
            windowR=0;windowL=0;trace=new StringBuilder();
            EdgeSampler.EdgeResult chord;
            screening=this;
            try{
                chord=ResearchResponsePort.sample(ctx,a.i,a.j,b.i,b.j,entryTime[w.from],EdgeSampler.NeedComponents.timeOnly(),true);
            }finally{screening=null;}
            if(!chord.valid || !Double.isFinite(windowR) || Math.abs(windowL-chord.distanceNm)>1e-8*Math.max(1,chord.distanceNm))continue;
            double oldR=0,oldL=0;
            for(int i=w.from;i<w.to;i++){oldR+=exposure[i];oldL+=distance[i];}
            double change=totalR/totalL-(totalR-oldR+windowR)/(totalL-oldL+windowL);
            System.out.println("WAVE_RANK "+w.from+" "+w.to+" "+change+" "+windowR+" "+trace);
            if(change>1e-12*Math.max(1,totalR/totalL))ranked.put(w,change);
            if(change>bestGain+1e-12*Math.max(1,totalR/totalL)){best=w;bestGain=change;}
        }
        return best;
    }
    BendShortcut.Window nextDisjoint(BendShortcut.Window first,List<GridPoint> parent,List<BendShortcut.Window> allowed) {
        int dropped=first.to-first.from-1;
        if(parent.size()!=route.size()-dropped) throw new IllegalStateException("Unexpected shortcut parent");
        BendShortcut.Window best=null;
        double bestValue=0;
        for(Map.Entry<BendShortcut.Window,Double> entry:ranked.entrySet()){
            BendShortcut.Window original=entry.getKey();
            if(original.from<=first.to && original.to>=first.from)continue;
            if(entry.getValue()<=bestValue)continue;
            int offset=original.from>first.to ? dropped : 0;
            int from=original.from-offset,to=original.to-offset;
            if(!parent.subList(from,to+1).equals(route.subList(original.from,original.to+1)))continue;
            for(BendShortcut.Window w:allowed){
                if(w.from==from && w.to==to){best=w;bestValue=entry.getValue();break;}
            }
        }
        return best;
    }
    double gain(){return bestGain;}
}
