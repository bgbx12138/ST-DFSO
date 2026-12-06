package Navigation.Navigation3D;

import Navigation.model.GridPoint;
import Navigation.model.GridRouteGraph;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Deque;
import java.util.HashSet;
import java.util.List;
import java.util.Random;
import java.util.Set;

/** Two disjoint local neighbourhoods of a paid complete voyage. Each owns its scored edits. */
final class ScaledRegionSearch {
    static final int SLOTS = 8;
    static final class Trial {
        final List<GridPoint> route;
        final int group; // -1 for a collaboration, otherwise 0 or 1
        final int firstParent;
        final int secondParent;

        Trial(List<GridPoint> route, int group, int firstParent, int secondParent) {
            this.route = route;
            this.group = group;
            this.firstParent = firstParent;
            this.secondParent = secondParent;
        }
    }

    private static final class Region {
        final int index;
        final Deque<GridPoint> left = new ArrayDeque<>();
        final Deque<GridPoint> right = new ArrayDeque<>();
        final Deque<GridPoint> straight = new ArrayDeque<>();
        boolean preferLeft;
        int completed;
        int bestSlot = -1;
        double bestCost;
        GridPoint best;

        Region(int index, double cost, boolean preferLeft) {
            this.index = index;
            bestCost = cost;
            this.preferLeft = preferLeft;
        }
        boolean hasOptions() { return !(left.isEmpty() && right.isEmpty() && straight.isEmpty()); }
        GridPoint next() {
            Deque<GridPoint> preferred = preferLeft ? left : right;
            Deque<GridPoint> other = preferLeft ? right : left;
            preferLeft = !preferLeft;
            if (!preferred.isEmpty()) return preferred.removeFirst();
            if (!other.isEmpty()) return other.removeFirst();
            return straight.pollFirst();
        }
    }

    private final List<GridPoint> seed;
    private final Set<GridPoint> occupied;
    private final GridRouteGraph graph;
    private final double limit;
    private final boolean collaboration;
    private final Region[] regions = new Region[2];
    private int nextGroup;
    private boolean submittedCombination;
    private final boolean rolling;
    private List<GridPoint> acceptedRoute;
    private double acceptedCost;
    private int acceptedSlot = -1;
    private final SpacingWindow spacingWindow;
    private final Set<List<GridPoint>> submitted = new HashSet<>();

    ScaledRegionSearch(List<GridPoint> seed, double cost, long randomSeed, GridRouteGraph graph, double limit, String mode) {
        if (!mode.equals("share") && !mode.equals("local") && !mode.equals("rolling") && !mode.equals("scaled")) throw new IllegalArgumentException("Invalid region mode: " + mode);
        this.seed = new ArrayList<>(seed);
        spacingWindow = mode.equals("scaled") ? new SpacingWindow(graph) : null;
        rolling = mode.equals("rolling") || spacingWindow != null;
        acceptedRoute = this.seed;
        acceptedCost = cost;
        occupied = new HashSet<>(seed);
        this.graph = graph;
        this.limit = limit;
        collaboration = mode.equals("share");
        double half = graph.routeDistanceNm(seed) / 2.0;
        double travelled = 0.0;
        List<Integer> front = new ArrayList<>(), back = new ArrayList<>();
        for (int i = 1; i < seed.size() - 1; i++) {
            travelled += graph.edgeDistanceNm(seed.get(i - 1), seed.get(i));
            (travelled <= half ? front : back).add(i);
        }
        Random order = new Random(randomSeed ^ 0x12BC0905L);
        Collections.shuffle(front, order);
        Collections.shuffle(back, order);
        regions[0] = select(front, -2, cost, randomSeed);
        regions[1] = select(back, anchor(0), cost, randomSeed);
        nextGroup = order.nextBoolean() ? 1 : 0;
    }

    private Region select(List<Integer> indices, int forbiddenNeighbour, double cost, long seedValue) {
        for (int index : indices) {
            if (Math.abs(index - forbiddenNeighbour) < 2) continue;
            Random rng = new Random(seedValue ^ (index * 104729L) ^ 0x722C36BEL);
            Region r = new Region(index, cost, rng.nextBoolean());
            GridPoint old = seed.get(index), a = seed.get(index - 1), b = seed.get(index + 1);
            List<GridPoint> options = new ArrayList<>();
            int radius = (int)Math.ceil(graph.getMaxEdgeSpanCells());
            for (int i = Math.max(0,old.i-radius); i<=Math.min(graph.getNy()-1,old.i+radius); i++) {
                for (int j = Math.max(0,old.j-radius); j<=Math.min(graph.getNx()-1,old.j+radius); j++) {
                    GridPoint p = new GridPoint(i,j);
                    if (occupied.contains(p) || !graph.isValidEdge(a,p) || !graph.isValidEdge(p,b)) continue;
                    List<GridPoint> candidate = new ArrayList<>(seed);
                    candidate.set(index,p);
                    if (valid(candidate)) options.add(p);
                }
            }
            Collections.shuffle(options,rng);
            for (GridPoint p : options) {
                long cross = (long)(b.j-a.j)*(p.i-old.i) - (long)(b.i-a.i)*(p.j-old.j);
                if (cross>0) r.left.addLast(p);
                else if (cross<0) r.right.addLast(p);
                else r.straight.addLast(p);
            }
            if (r.hasOptions()) return r;
        }
        return null;
    }

    private boolean valid(List<GridPoint> r) {
        return graph.validate(r,seed.get(0),seed.get(seed.size()-1),limit).valid;
    }
    void inheritSlot(int s) {acceptedSlot=s;}
    int anchor(int group) { return regions[group] == null ? -2 : regions[group].index; }
    boolean handles(int fish) {
        return fish>=1 && fish<=SLOTS && (regions[0]!=null || regions[1]!=null);
    }

    Trial propose() {
        Region a=regions[0], b=regions[1];
        if (collaboration && !submittedCombination && a!=null && b!=null && a.completed>=2 && b.completed>=2
                && a.best!=null && b.best!=null && !a.best.equals(b.best)) {
            List<GridPoint> joined = new ArrayList<>(seed);
            joined.set(a.index,a.best);
            joined.set(b.index,b.best);
            if (valid(joined)) {
                submittedCombination=true;
                return new Trial(joined,-1,a.bestSlot,b.bestSlot);
            }
        }
        for (int i=0;i<2;i++) {
            int group=nextGroup;
            nextGroup=1-nextGroup;
            Region r=regions[group];
            if (r==null) continue;
            GridPoint p;
            while ((p = r.next()) != null) {
                if (spacingWindow != null) {
                    List<GridPoint> child = spacingWindow.propose(acceptedRoute,r.index,p,limit);
                    if (child == null || !submitted.add(child)) continue;
                    int changed=0;
                    StringBuilder edits=new StringBuilder();
                    for (int k=0;k<child.size();k++) {
                        GridPoint x=child.get(k);
                        if (!x.equals(acceptedRoute.get(k))) {
                            if (changed++>0) edits.append(';');
                            edits.append(k).append(',').append(x.i).append(',').append(x.j);
                        }
                    }
                    System.out.printf("SCALED_MOVE parent=%d anchor=%d raw=%d,%d changed=%d edits=%s%n",
                            acceptedSlot,r.index,p.i,p.j,changed,edits);
                    return new Trial(child,group,acceptedSlot,-1);
                }
                List<GridPoint> trial = new ArrayList<>(rolling ? acceptedRoute : seed);
                trial.set(r.index, p);
                if (rolling && acceptedSlot >= 0 && (!valid(trial) || new HashSet<>(trial).size() != trial.size())) continue;
                return new Trial(trial, group, rolling ? acceptedSlot : -1, -1);
            }
        }
        return null;
    }

    void record(Trial trial, int slot, double cost, boolean withinTime) {
        if (trial.group<0 || !withinTime || !Double.isFinite(cost) || cost<0 || cost>=1e17) return;
        Region r=regions[trial.group];
        r.completed++;
        if (rolling && cost < acceptedCost) {
            acceptedRoute = new ArrayList<>(trial.route);
            acceptedCost = cost;
            acceptedSlot = slot;
        }
        if (cost<r.bestCost) {
            r.bestCost=cost;
            r.best=trial.route.get(r.index);
            r.bestSlot=slot;
        }
    }
}

