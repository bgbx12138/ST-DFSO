package Navigation.Navigation3D;
import Navigation.model.GridPoint;
import Navigation.model.GridRouteGraph;
import java.util.*;

final class SectionSearch {
    static final int SLOTS=ScaledRegionSearch.SLOTS;
    static final class Trial {
        final List<GridPoint> route;
        final int group,firstParent,secondParent;
        final ScaledRegionSearch.Trial regional;
        Trial(List<GridPoint> p,int parent) {route=p; group=2; firstParent=parent; secondParent=-1; regional=null;}
        Trial(ScaledRegionSearch.Trial t) {route=t.route;group=t.group;firstParent=t.firstParent;secondParent=t.secondParent;regional=t;}
    }
    private final long seed;
    private final GridRouteGraph graph;
    private final double limit,seedCost;
    private final String mode;
    private final List<GridPoint> initial;
    private final BendShortcut finder;
    private BendShortcut.Window selected, first;
    private MotionSeed profile;
    private List<GridPoint> bendParent;
    private int parentSlot=-1;
    private double parentCost;
    private ScaledRegionSearch regional;
    private boolean probing;
    private WaypointTrial.Pick waypoint;
    private boolean testingWaypoint;
    private boolean testingFollow;
    private WaypointTrial.Pick secondMove, continuationParent;
    private boolean testingContinuation, deferContinuation;
    private double secondMoveCost;
    private int secondSlot;
    private WaypointTrial.Pick firstMove, followParent;
    private double firstMoveCost;
    private int firstMoveSlot;
    private final Navigation.Navigation3D.fsa.FsaContext context;
    SectionSearch(List<GridPoint> start,double cost,long seed,Navigation.Navigation3D.fsa.FsaContext context,double limit,String mode) {
        this.context=context;
        GridRouteGraph graph=context.routeGraph;this.seed=seed;this.graph=graph;this.limit=limit;seedCost=cost;initial=start;
        boolean use=mode.equals("wave"); this.mode=use ? "scaled" : mode;
        finder=use ? new BendShortcut(graph,limit) : null;
        if(use) {
            bendParent=start;parentCost=cost;
            profile=MotionSeed.forRoute(start);
            List<BendShortcut.Window> windows=finder.options(start);
            selected=profile.select(windows,context);first=selected;
            System.out.printf(Locale.ROOT,"MOTION_WINDOW eligible=%d from=%d to=%d gain=%.17g%n",windows.size(),
                    selected==null?-1:selected.from,selected==null?-1:selected.to,selected==null?0:profile.gain());
        }
        if(use && selected==null)waypoint=WaypointTrial.choose(start,profile,context,limit,cost);
        reset(start,cost,-1);
    }
    private void reset(List<GridPoint> p,double cost,int slot) {
        regional=new ScaledRegionSearch(p,cost,seed,graph,limit,mode);regional.inheritSlot(slot);
    }
    int anchor(int g){return probing ? -2 : regional.anchor(g);}
    boolean handles(int fish){return fish>=1 && fish<=SLOTS && (selected!=null || waypoint!=null || followParent!=null || continuationParent!=null || regional.handles(fish));}
    Trial propose() {
        probing=false;
        testingWaypoint=false;
        testingFollow=false;
        testingContinuation=false;
        if(continuationParent!=null && !deferContinuation) {
            WaypointTrial.Pick parent=continuationParent;
            continuationParent=null;
            WaypointTrial.Pick p=profile.nextMove(parent.route,parent.index,context,limit,secondMoveCost);
            if(p!=null){
                probing=true;testingContinuation=true;
                GridPoint q=p.route.get(p.index);
                System.out.printf(Locale.ROOT,"CONTINUE_MOVE parent=%d index=%d i=%d j=%d%n",parent.index,p.index,q.i,q.j);
                return new Trial(p.route,secondSlot);
            }
        }
        deferContinuation=false;
        if(followParent!=null) {
            WaypointTrial.Pick parent=followParent;
            followParent=null;
            WaypointTrial.Pick follow=profile.nextMove(parent.route,parent.index,context,limit,firstMoveCost);
            if(follow!=null) {
                probing=true;testingFollow=true;secondMove=follow;profile.startLearningCandidate();
                GridPoint q=follow.route.get(follow.index);
                System.out.printf(Locale.ROOT,"FOLLOW_MOVE first=%d index=%d i=%d j=%d%n",parent.index,follow.index,q.i,q.j);
                return new Trial(follow.route,firstMoveSlot);
            }
        }
        if(waypoint!=null){
            WaypointTrial.Pick p=waypoint;waypoint=null;probing=true;testingWaypoint=true;
            firstMove=p;profile.startLearningCandidate();
            GridPoint q=p.route.get(p.index);
            System.out.printf("WAYPOINT_MOVE index=%d i=%d j=%d%n",p.index,q.i,q.j);
            return new Trial(p.route,-1);
        }
        if(selected!=null) {
            BendShortcut.Window w=selected;selected=null;
            BendShortcut.Proposal p=finder.single(bendParent,w);
            if(p!=null) {
                probing=true;
                System.out.printf("BEND_MOVE parent=%d spans=%d,%d before=%d after=%d%n",parentSlot,w.from,w.to,bendParent.size(),p.route.size());
                return new Trial(p.route,parentSlot);
            }
        }
        ScaledRegionSearch.Trial t=regional.propose();return t==null?null:new Trial(t);
    }
    static boolean improves(double parent,double child,boolean timely) {return timely && Double.isFinite(child) && child>=0 && child<parent;}
    void record(Trial t,int slot,double selectedObjectiveCost,boolean timely) {
        if(testingContinuation){
            System.out.printf(Locale.ROOT,"CONTINUE_SCORE parent=%.17g value=%.17g timely=%b improved=%b%n",secondMoveCost,selectedObjectiveCost,timely,improves(secondMoveCost,selectedObjectiveCost,timely));
            return;
        }
        if(testingFollow) {
            profile.finishLearningCandidate();
            boolean keep=improves(firstMoveCost,selectedObjectiveCost,timely);
            if(keep){continuationParent=secondMove;secondMoveCost=selectedObjectiveCost;secondSlot=slot;deferContinuation=true;}
            System.out.printf(Locale.ROOT,"FOLLOW_SCORE parent=%.17g value=%.17g timely=%b improved=%b%n",firstMoveCost,selectedObjectiveCost,timely,keep);
            return;
        }
        if(testingWaypoint){
            profile.finishLearningCandidate();
            boolean keep=improves(seedCost,selectedObjectiveCost,timely);
            System.out.printf(Locale.ROOT,"WAYPOINT_SCORE value=%.17g timely=%b accepted=%b%n",selectedObjectiveCost,timely,keep);
            if(keep){followParent=firstMove;firstMoveCost=selectedObjectiveCost;firstMoveSlot=slot;}
            return;
        }
        if(t.regional!=null){regional.record(t.regional,slot,selectedObjectiveCost,timely);return;}
        if(improves(parentCost,selectedObjectiveCost,timely)) {
            reset(t.route,selectedObjectiveCost,slot);
            if(t.firstParent==-1){
                bendParent=t.route; parentSlot=slot; parentCost=selectedObjectiveCost;
                selected=profile.nextDisjoint(first,bendParent,finder.options(bendParent));
                System.out.printf("DESCENT_PARENT accepted=%d from=%d to=%d%n",slot,
                    selected==null?-1:selected.from,selected==null?-1:selected.to);
            }
        }
    }
}
