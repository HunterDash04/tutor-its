import json, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt, numpy as np
AZUL, NARANJA, GRIS, TINTA, TINTA2 = '#2a78d6', '#eb6834', '#8a8984', '#0b0b0b', '#52514e'
plt.rcParams.update({'font.family': 'Liberation Sans', 'font.size': 10, 'axes.edgecolor': '#b5b4ae', 'axes.labelcolor': TINTA,
    'xtick.color': TINTA2, 'ytick.color': TINTA2, 'axes.spines.top': False, 'axes.spines.right': False,
    'axes.grid': True, 'grid.color': '#e6e5e0', 'grid.linewidth': 0.6, 'axes.axisbelow': True,
    'savefig.dpi': 300, 'savefig.bbox': 'tight', 'legend.frameon': False})
r = json.load(open('resultados/rendimiento.json'))
fig, ax = plt.subplots(1, 2, figsize=(9.6, 3.6))
tr = list(r['ciclo_por_historial'])
med = [r['ciclo_por_historial'][k]['mediana_ms'] for k in tr]; p95 = [r['ciclo_por_historial'][k]['p95_ms'] for k in tr]
x = np.arange(len(tr))
ax[0].plot(x, med, marker='o', color=AZUL, lw=2, label='Mediana'); ax[0].plot(x, p95, marker='o', color=NARANJA, lw=2, label='Percentil 95')
for i, (a, b) in enumerate(zip(med, p95)):
    ax[0].text(i, b + 3, f'{b:.0f}', ha='center', fontsize=8.5, color=NARANJA); ax[0].text(i, a - 7, f'{a:.0f}', ha='center', fontsize=8.5, color=AZUL)
ax[0].set_xticks(x, tr); ax[0].set_xlabel('Intentos previos del estudiante'); ax[0].set_ylabel('Tiempo del ciclo (ms)')
ax[0].set_ylim(0, max(p95) * 1.4); ax[0].legend(loc='lower right'); ax[0].set_title('a) Según el tamaño del historial', fontsize=10, loc='left', color=TINTA)
nc = [1, 10, 25]
m2 = [r[f'concurrencia_{n}']['mediana_ms'] / 1000 for n in nc]; q2 = [r[f'concurrencia_{n}']['p95_ms'] / 1000 for n in nc]
w = 0.36; xx = np.arange(3)
ax[1].bar(xx - w/2, m2, w, color=AZUL, label='Mediana'); ax[1].bar(xx + w/2, q2, w, color=NARANJA, label='Percentil 95')
for i in range(3):
    ax[1].text(xx[i] - w/2, m2[i] + 0.05, f'{m2[i]:.2f}', ha='center', fontsize=8.5); ax[1].text(xx[i] + w/2, q2[i] + 0.05, f'{q2[i]:.2f}', ha='center', fontsize=8.5)
ax[1].axhline(1, ls='--', color=GRIS, lw=1); ax[1].text(2.45, 1.06, 'Límite de 1 s', ha='right', fontsize=8.5, color=TINTA2)
ax[1].set_xticks(xx, [f'{n} usuario' if n == 1 else f'{n} usuarios' for n in nc]); ax[1].set_ylabel('Tiempo del ciclo (s)')
ax[1].set_title('b) Según los usuarios concurrentes', fontsize=10, loc='left', color=TINTA); ax[1].legend(loc='upper left')
fig.tight_layout(); fig.savefig('resultados/fig_31_rendimiento.png', facecolor='white')
