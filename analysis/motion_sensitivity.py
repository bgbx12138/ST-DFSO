"""Fixed-route sensitivity to sway and surge for Supplementary Section S2.3."""
import math
import statistics

from statistical_methods import csvout


def route_order(reference, comparator):
    if abs(reference - comparator) <= 1e-12 * max(1, abs(reference), abs(comparator)):
        return 'tie'
    return 'ST-DFSO' if reference < comparator else 'comparator'


def write_sensitivity(outcomes, output, symbols, target_labels):
    components = []
    routes = {}
    for outcome in outcomes:
        job = outcome['job']
        if job['arm'] != 'OFF_SF':
            continue
        final = outcome['final']
        metric = final['five_goal_values']
        exposure = final['motion_exposure_by_component']
        if not math.isclose(sum(exposure.values()), metric['SAFETY_EXPOSURE'], rel_tol=1e-10):
            raise ValueError('Component exposures do not sum to CEV for ' + job['id'])
        row = dict(run_id=job['id'], scene=job['scene'], replicate=job['replicate'],
                   seed=job['seed'], objective=symbols[job['goal']],
                   algorithm=target_labels.get(job['method'], 'ST-DFSO'),
                   distance_nm=final['distance_n_mile'], MMC=metric['SAFETY_DENSITY'],
                   CEV=metric['SAFETY_EXPOSURE'], **exposure)
        row['sway_surge_share'] = (row['sway'] + row['surge']) / row['CEV']
        components.append(row)
        routes[row['scene'], row['replicate'], row['objective'], row['algorithm']] = row
    if len(components) != len(routes) or len(routes) != 360:
        raise ValueError('Expected the 360 distinct main-comparison routes')

    settings = {'double_sway': ('sway',), 'double_surge': ('surge',),
                'double_both': ('sway', 'surge')}
    unchanged = dict.fromkeys(settings, 0)
    pairs = []
    for scene, replicate, objective, algorithm in sorted(routes):
        if objective not in ('MMC', 'CEV') or algorithm == 'ST-DFSO':
            continue
        reference = routes[scene, replicate, objective, 'ST-DFSO']
        other = routes[scene, replicate, objective, algorithm]
        if reference['seed'] != other['seed']:
            raise ValueError('Unmatched seeds for ' + reference['run_id'])
        original = route_order(reference[objective], other[objective])
        pair = dict(scene=scene, replicate=replicate, objective=objective, comparator=algorithm,
                    st_run=reference['run_id'], comparator_run=other['run_id'],
                    baseline_st=reference[objective], baseline_comparator=other[objective],
                    baseline_order=original)
        for name, channels in settings.items():
            costs = []
            for route in (reference, other):
                # Each stored contribution already includes its baseline weight.
                cost = route['CEV'] + sum(route[c] for c in channels)
                if objective == 'MMC':
                    cost /= route['distance_nm']
                costs.append(cost)
            order = route_order(*costs)
            pair[name + '_st'], pair[name + '_comparator'] = costs
            pair[name + '_order'] = order
            unchanged[name] += int(order == original)
        pairs.append(pair)
    if len(pairs) != 108:
        raise ValueError('Expected 54 paired routes for each motion objective')
    csvout(output / 'MOTION_COMPONENTS360.csv', components)
    csvout(output / 'MOTION_SENSITIVITY108.csv', pairs)
    shares = [row['sway_surge_share'] for row in components]
    return dict(routes=len(routes), pairs=len(pairs), ordering_retained=unchanged,
                sway_surge_share=dict(minimum=min(shares), median=statistics.median(shares),
                                      maximum=max(shares)))
