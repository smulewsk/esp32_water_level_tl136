#!/usr/bin/env python3
"""Battery life estimate for esp32_water_level_tl136. Edit the constants after measuring a real board.
Run: python3 docs/battery_model.py"""
# Battery life model for esp32_water_level_tl136 (rev A board). All currents from the cell.
V_BAT=3.7; ETA=0.85; V_LOOP=24.0
CELL_MAH=3000; USABLE=0.85          # usable above FW cutoff
SELF_PCT_MONTH=1.5                  # Li-ion self-discharge
def wake_mas(loop_ma, wifi_s, wifi_ma, mqtt_s, mqtt_ma, warm_s=1.55, cpu_ma=30):
    boost_in = V_LOOP*loop_ma/(ETA*V_BAT)
    return 0.35*cpu_ma + warm_s*(cpu_ma+boost_in) + wifi_s*wifi_ma + mqtt_s*mqtt_ma
CASES={
 'best':    dict(wake=wake_mas(4, 1.2,90, 1.4,65)),
 'typical': dict(wake=wake_mas(12,2.0,95, 1.8,70)),
 'worst':   dict(wake=wake_mas(20,4.0,100,2.5,80)),
}
SLEEP_UA={'revA':{'best':75,'typical':90,'worst':130},'opt':{'best':15,'typical':20,'worst':30}}
INTERVALS=[('5 min',300),('15 min',900),('30 min',1800),('1 h',3600),('2 h',7200),('4 h',14400),('6 h',21600),('12 h',43200),('24 h',86400)]
usable=CELL_MAH*USABLE
self_mah_day=CELL_MAH*SELF_PCT_MONTH/100/30
def days(board, case, T):
    w=CASES[case]['wake']/3600.0
    per_day = 86400/T*w + SLEEP_UA[board][case]/1000*24 + self_mah_day
    return usable/per_day, per_day
if __name__=='__main__':
    for c in CASES: print(c, 'wake mAs=%.0f mAh=%.3f'%(CASES[c]['wake'],CASES[c]['wake']/3600))
    print('self mAh/day %.2f'%self_mah_day)
    for b in SLEEP_UA:
        print(b)
        for n,T in INTERVALS:
            print('%-7s'%n, ' '.join('%6.0f'%days(b,c,T)[0] for c in ['worst','typical','best']), ' typ mAh/day %.2f'%days(b,'typical',T)[1])
