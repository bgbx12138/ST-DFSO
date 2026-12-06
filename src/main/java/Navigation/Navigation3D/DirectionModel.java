package Navigation.Navigation3D;
import java.util.*;

final class DirectionModel {
    static final class Input {
        final double height, period, speed, angle, cos, sin;
        Input(double h,double t,double u,double heading,double waveFrom) {
            height=h;period=t;speed=u;
            angle=Math.abs(Math.IEEEremainder(waveFrom-heading,360.0));
            cos=Math.cos(Math.toRadians(angle));sin=Math.sin(Math.toRadians(angle));
        }
        boolean valid() {return height>=0 && period>0 && speed>0 && Double.isFinite(height+period+speed+angle);}
        public boolean equals(Object other) {
            if(!(other instanceof Input))return false;
            Input b=(Input)other;return height==b.height && period==b.period && speed==b.speed && angle==b.angle;
        }
        public int hashCode(){return Objects.hash(height+0.0,period,speed,angle+0.0);}
    }
    private final LinkedHashMap<Input,Double> data=new LinkedHashMap<>();
    void learn(Input input,double cost) {
        if(!input.valid() || !Double.isFinite(cost) || cost<0)throw new IllegalArgumentException("Invalid initial observation");
        data.putIfAbsent(input,cost);
    }
    Set<Map.Entry<Input,Double>> entries(){return Collections.unmodifiableMap(data).entrySet();}
    private static double rel(double x,double y) {return x+y==0?0:2*(x-y)/(x+y);}
    static double squared(Input a,Input b) {
        double x=a.cos-b.cos,y=a.sin-b.sin,h=rel(a.height,b.height),t=rel(a.period,b.period),u=rel(a.speed,b.speed);
        return x*x+y*y+h*h+t*t+u*u;
    }
    double estimate(Input target) {
        if(!target.valid() || data.isEmpty())return Double.NaN;
        Double exact=data.get(target);if(exact!=null)return exact;
        double[] ds={Double.POSITIVE_INFINITY,Double.POSITIVE_INFINITY,Double.POSITIVE_INFINITY},cost=new double[3];
        for(Map.Entry<Input,Double> x:data.entrySet()){
            double d=squared(target,x.getKey());
            if(d==0)return x.getValue();
            for(int i=0;i<ds.length;i++)if(d<ds[i]){
                for(int j=ds.length-1;j>i;j--){ds[j]=ds[j-1];cost[j]=cost[j-1];}
                ds[i]=d;cost[i]=x.getValue();break;
            }
        }
        double numerator=0,denominator=0;
        for(int i=0;i<ds.length && Double.isFinite(ds[i]);i++){
            double w=ds[0]/ds[i];numerator+=w*cost[i];denominator+=w;
        }
        return numerator/denominator;
    }
}
