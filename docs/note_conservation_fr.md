---
title: "Note de conservation — Connectivité écologique : Mont-Saint-Bruno à Mont-Saint-Hilaire"
subtitle: "Identification des traverses fauniques prioritaires et des boisés relais non protégés dans la vallée du Richelieu"
date: "2026-12-01"
lang: fr
format:
  pdf:
    geometry: margin=0.75in
    fontsize: 10pt
  html:
    toc: false
---

# Note de conservation — Connectivité écologique
**Corridor Mont-Saint-Bruno ↔ Mont-Saint-Hilaire (Montérégie, Québec)**  
*Document d'aide à la décision pour la conservation volontaire et la planification municipale des corridors écologiques*

---

## 1. Résumé exécutif et contexte de conservation

Le **Parc national du Mont-Saint-Bruno** (massif principal de 822 ha) et le complexe protégé du **Mont-Saint-Hilaire / Réserve naturelle Gault** (1 074 ha) constituent deux noyaux de biodiversité phares de la *Trame verte et bleue* du Grand Montréal. Séparés d'environ 12 km par la vallée périurbaine du Richelieu, ils s'inscrivent dans une matrice dominée par l'agriculture intensive à grand interligne (**54,4 %**) et les milieux anthropiques (**28,7 %**), ne laissant que **13,6 %** de couvert forestier.

À partir de données ouvertes provinciales (Données Québec, CC-BY 4.0) et de la théorie des circuits électriques (`Circuitscape.jl`), nous avons modélisé la probabilité de dispersion d'un mammifère forestier sensible à la fragmentation (Pékan, *Pekania pennanti*, comme espèce focale) à une résolution de **30 m × 30 m** (`EPSG:32188`) afin de répondre à deux questions opérationnelles :
1. **Où se situent les principaux goulots d'étranglement** le long de l'**autoroute 20**, de la **route 116** et de la **route 133** ?
2. **Quels boisés non protégés** offrent le meilleur retour sur investissement pour les démarches de **conservation volontaire** en terres privées ?

![Carte exécutive de connectivité écologique](executive_connectivity_map.png)

---

## 2. Méthodologie et robustesse du modèle

- **Aire d'étude :** 364,5 km² (`436 × 929` pixels de 30 m, `EPSG:32188`), incluant une zone tampon de 4,5 km autour des deux monts afin de limiter les effets de bordure.
- **Matrice de résistance (`config/resistance_map.csv`) :** Attribution de coûts de résistance (`1–1000`) aux 23 classes officielles `CODE_RCL_A` d'*Utilisation du territoire 2020* (MELCCFP) selon la littérature scientifique régionale et spécifique à l'espèce (Albert et al., 2017 ; Koen et al., 2012 ; LaPoint et al., 2013 ; Bowman et al., 2020). Le réseau routier (*AQréseau*) a été extrait par requêtes SQL sur GeoPackage et gravé en ordre croissant de coût (`locale : 150`, `artère/nationale : 400`, `autoroute : 1000`) avec l'option `all_touched=True` pour prévenir toute fuite diagonale de courant (connectivité à 8 voisins).
- **Noyaux de conservation :** Les aires protégées (*Registre des aires protégées*, `AP_REG_S`) ont été fusionnées (*dissolve*) pour regrouper les désignations chevauchantes au Mont-Saint-Hilaire avant filtrage (`>= 50 ha`). Un réseau régional à 5 noyaux ainsi qu'un scénario dédié à 2 noyaux (**Mont-Saint-Bruno ↔ Mont-Saint-Hilaire**) ont été résolus (`cg+amg`, 8 voisins).
- **Analyse de sensibilité (3 scénarios de résistance) :** La géométrie des corridors demeure remarquablement stable entre les scénarios `baseline` (référence), `barrier_heavy` (barrières renforcées de +25 à +50 %) et `ag_permissive` (résistance agricole réduite de 50 %) :

| Comparaison de scénarios | Corrélation de Spearman ($\rho$) | Chevauchement (Top 5 %) | Indice de Jaccard |
| :--- | :---: | :---: | :---: |
| `baseline` vs `barrier_heavy` | **0,9992** | **97,4 %** | `0,949` |
| `baseline` vs `ag_permissive` | **0,9901** | **89,9 %** | `0,816` |
| `barrier_heavy` vs `ag_permissive` | **0,9876** | **87,9 %** | `0,784` |

**87,7 %** (**1 503,5 ha**) des goulots d'étranglement du top 5 % de référence demeurent dans le top 5 % sous *l'ensemble des trois scénarios*, démontrant que les secteurs prioritaires reflètent la structure réelle du paysage plutôt que le choix des paramètres.

---

## 3. Sites d'intervention prioritaires (Sites A à E)

La modélisation dédiée révèle **deux grands arcs de dispersion** à travers la vallée du Richelieu : un **arc sud** reliant le Mont-Saint-Bruno au flanc sud du Mont-Saint-Hilaire via Saint-Basile-le-Grand, la route 116, la rivière Richelieu et Otterburn Park ; et un **arc nord** franchissant l'**autoroute 20** et la **route 116** au nord de Beloeil et de Mont-Saint-Hilaire.

| Site | Localisation et enjeu | Coordonnées (WGS84) | Signal du modèle | Intervention recommandée |
| :---: | :--- | :---: | :--- | :--- |
| **A** | **Boisés non protégés — flanc SO du Mont-Saint-Hilaire** (Otterburn Park / Saint-Mathias) | `45,5249°N, 73,1790°O` | **222 ha** de boisés non protégés (boisé #1 : 102,2 ha ; courant norm. maximal = `1,00`) | **Conservation volontaire (Priorité 1) :** Cibler les propriétaires privés pour des servitudes de conservation, ententes d'intendance ou acquisitions municipales. |
| **B** | **Traverse Route 116 Nord** (*boul. Laurier / Sir-Wilfrid-Laurier*) | `45,5862°N, 73,1360°O` | **Traverses routières #1–2** (tronçon critique de 432 m ; bordé de 15,2 ha de boisés relais) | **Atténuation routière et zones tampons :** Inspecter les ponceaux existants, protéger les boisés d'approche de part et d'autre et évaluer des clôtures de guidage. |
| **C** | **Traverse Route 116 Centre** (Saint-Basile-le-Grand / McMasterville) | `45,5425°N, 73,2435°O` | **Traverses routières #4–5** (tronçon de 303 m au cœur de la vallée du Richelieu) | **Concertation municipale et MTMD :** Préserver les bandes riveraines et haies brise-vent adjacentes ; évaluer la signalisation faunique et l'adaptation de ponceaux. |
| **D** | **Traverses Autoroute 20 Nord** (Beloeil / Saint-Mathieu-de-Beloeil) | `45,5944°N, 73,1930°O` | **Traverses autoroutières #6, #8, #10** (600 m cumulés ; reliés à un boisé relais de 21,9 ha) | **Audit de perméabilité autoroutière :** Évaluer l'aménagement de banquettes sèches dans les ponceaux hydrauliques sous l'A-20 et sécuriser les boisés relais nord. |
| **E** | **Route 133 (*ch. des Patriotes*) et boisés relais sud** | `45,4941°N, 73,2559°O` | **Traverse routière #3** (328 m) + **63,5 ha** de boisés non protégés (rangs #5, #6, #8) | **Intendance agricole et riveraine :** Implanter des bandes riveraines arbustives le long des tributaires du Richelieu et soutenir des haies agroforestières entre les boisés. |

---

## 4. Feuille de route opérationnelle

1. **Démarchage en conservation volontaire (0–6 mois) :** Croiser le **Site A** (`outputs/msb_msh_direct_priority_woodlots.gpkg`) avec le rôle d'évaluation foncière municipal afin d'identifier les propriétaires clés pour des démarches de sensibilisation et de servitudes de conservation.
2. **Validation terrain et inventaire des ponceaux (6–12 mois) :** Effectuer des relevés de terrain (suivi de mortalité routière, caméras de surveillance, inventaire des ponceaux) aux **Sites B, C et D** (`outputs/msb_msh_direct_priority_road_crossings.gpkg`).
3. **Intégration à la planification municipale :** Transmettre la couche consensuelle des goulots d'étranglement (`outputs/consensus_top5_pinch_points.gpkg`) à la MRC de La Vallée-du-Richelieu et à l'Agglomération de Longueuil en appui au *Plan régional des milieux humides et hydriques (PRMHH)* et aux règlements de corridors écologiques.

---

## 5. Guide de stylisation QGIS 3.44 LTR
Pour explorer ou personnaliser la carte dans **QGIS** :
1. Charger `outputs/msb_msh_direct_curmap_norm.tif` → Symbologie : *Pseudo-couleur à bande unique* (`Inferno`), min `0,0`, coupure cumulative à `99 %`.
2. Charger `data/processed/focal_cores.gpkg` → Remplissage foncé avec contour cyan (`#38bdf8`, 2 pt).
3. Charger `outputs/msb_msh_direct_priority_woodlots.gpkg` et `outputs/msb_msh_direct_priority_road_crossings.gpkg` → Mettre en valeur les secteurs prioritaires en vert (`#00e676`) et jaune (`#ffea00`).
4. Charger `outputs/consensus_top5_pinch_points.gpkg` → Superposition semi-transparente hachurée illustrant la robustesse des corridors sur les 3 scénarios.
