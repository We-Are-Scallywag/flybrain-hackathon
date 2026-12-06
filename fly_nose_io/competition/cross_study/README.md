# Identity transfer between two recorded fly receptor panels

**The fly circuit did not show a clear wiring advantage on these independently recorded views.** Of 34 directional predictions, reconstructed wiring identified 13, role-rewired wiring 12, random wiring 9, and simple receptor-class means 16. The observations cover 17 distinct odor identities in two directions. This small descriptive test contains no simulated repetition, only one DEV wiring seed and no trained parameters. It is separate from the registered studies of artificial receptor loss.

| Representation | 2006 gallery → 2008 query / 17 | 2008 gallery → 2006 query / 17 | Both directions / 34 |
|---|---:|---:|---:|
| Receptor-class means | 8 | 8 | 16 |
| Reconstructed wiring | 7 | 6 | 13 |
| Role-block degree-preserving rewiring | 6 | 6 | 12 |
| Random wiring | 4 | 5 | 9 |

When the two directions are kept together for each molecule, the reconstructed model did better, equally well, or worse than rewired for 2, 14 and 1 odors respectively. These counts are 6, 9 and 2 against random and 1, 13 and 3 against receptor means. The sample represents study-averaged receptor responses, with one reference and one recorded query per odor per direction. FlyNose's activity is simulated from these real inputs. The two publications came from an overlapping lab team; animals and electrodes were not tracked as cross-study pairs. [Raw predictions](predictions.csv) · [Eligibility committed before scoring](ELIGIBILITY.md)

## Where the paired measurements came from

Kreher et al. describe testing the same odor/receptor combinations previously measured by Hallem & Carlson, and directly compare spike rates and airflow in the two recording campaigns. Their high-dose panel used the empty-neuron system in Drosophila; five tested receptors also map unambiguously to the adult circuit. Both studies used nominal 10⁻² dilutions, 0.5-second stimuli and response changes in spikes per second. Carrier and odor stream flows were 24 and 5.9 mL/s in the earlier study and 37.5 and 3.75 mL/s in the later study. Nominal dilution consequently does not give identical delivered concentration. Kreher Table S1A reports means across at least six preparations/measurements as specified in its figure; the 2006 study reports n=4 or 6 depending on the response and stimuli. Neither study provides cell-by-cell repeated activity for the neurons in the connectome. [Hallem & Carlson 2006 and supplement Table S1](https://ars.els-cdn.com/content/image/1-s2.0-S0092867406003631-mmc1.pdf) · [Kreher et al., Methods and Figure 1](https://pmc.ncbi.nlm.nih.gov/articles/PMC2496968/) · [Kreher supplement Table S1A](https://ars.els-cdn.com/content/image/1-s2.0-S0896627308005035-mmc1.pdf)

The maximum verified overlap comprises **85 out of 85 cells in each study**, with 17 exact InChIKeys for Or2a (DA4m), Or7a (DL5), Or35a (VC3), Or47a (DM3) and Or82a (VA6). All five are outside the authors’ explicit list of receptor rows reused from Kreher 2005 in their 2008 Fig. 1A. We reconciled each of the 85 values to the original high-dose primary supplement. [Paired responses](measured.csv) · [Primary table reconciliation code](transfer.py)

The screen looked only at same-preparation electrophysiology columns with adult-mapped odorant receptor files in the pinned DoOR package. It excluded same-publication pairs, missing entries, unnamed substances, mutation/secondary reanalyses and ambiguous glomerular annotations. In particular, DoOR identifies Schmuker 2007 as a reuse of de Bruyne 2001. The full machine-readable overlap table contains all screened pairs sharing five channels, including unsuccessful rectangles, and the JSON lists the exact chemical and receptor identities. Pair selection used the greatest complete area among pairs with verified comparable preparations, recorded units and provenance. [All sizes](overlap.csv) · [Identities](overlap.json) · [DoOR study metadata](https://github.com/ropensci/DoOR.data/blob/db323a496577c4b4a72b5c2fcd1859e07521ffb5/data/door_dataset_info.csv)

| Source pair | Complete odors × channels | Selection evidence |
|---|---:|---|
| Hallem 2004 EN and Hallem 2006 EN | 10 × 23 | Largest numerical overlap. The 2006 paper describes expanding the earlier ten-odor panel. Separate recordings for these ten were unresolved. The 2004 source records inconsistent spontaneous-activity subtraction, with spontaneous values missing in 18 of these 23 channel files. The full block cannot be harmonized from DoOR alone. |
| Hallem 2006 EN and Kreher 2008 EN | 17 × 5 | Selected. Independently measured, same empty-neuron preparation and nominal dose, all source rates reconciled. |
| de Bruyne 2001 WT and Hallem 2004 WT | 10 × 8 | Lower numeric coverage, the 2004 baseline convention varies. |
| de Bruyne 2010 WT and Marshall 2010 WT | 8 × 7 | Lower numeric coverage, no claim of independently verified eligibility. |
| Dobritsa 2003 EN and Hallem 2004 EN | 11 × 5 | Lower numeric coverage, 2003 baseline not reported in DoOR. |
| Hallem 2004 EN and Kreher 2008 EN | 11 × 5 | Lower numeric coverage, 2004 baseline convention varies. |
| Dobritsa 2003 EN and Hallem 2006 EN | 10 × 5 | Lower numeric coverage, 2003 baseline not reported in DoOR. |

## Spontaneous-rate correction for the existing flagship study

Both DoOR columns used in this transfer contain the published odor-evoked change **plus the channel’s spontaneous rate**. Subtracting that rate recovers the paper’s signed response. We checked the original Hallem Table S1 for every one of the 110 molecules and 23 flagship channels, matching 2,530/2,530 cells and every one of the 23 spontaneous rates exactly. All 775 negative published responses match. Eighty DoOR values were still negative after the offset, which explains why inspecting signs alone could misidentify the convention. For 2-heptanone and Or2a, the 2006 paper reports 39 spikes/s and spontaneous rate 8, while DoOR stores 47. In the 2008 paper these numbers are 28 and 17, while DoOR stores 45. [Machine-readable primary reconciliation](primary_reconciliation.json) · [Hallem Table S1](https://ars.els-cdn.com/content/image/1-s2.0-S0092867406003631-mmc1.pdf) · [DoOR’s treatment of spontaneous rates](https://pmc.ncbi.nlm.nih.gov/articles/PMC4766438/)

The pre-existing flagship’s frozen generator adds spontaneous firing rate once more before rectification and artificial corruption. Its input is a measured-profile-derived transform with an extra receptor-specific offset. Its original raw scores remain reproducible under that transform. The present comparison uses the signed change verified against both papers, rectifies it to excite the model, and adds no background or artificial measurement noise. Each response is divided equally among the pack's ORNs of that receptor, then the whole nonzero view is normalized to total drive four. The other receptor classes remain silent. Both studies had an all-nonpositive profile for 2-methylphenol in these five channels; the corresponding zero vector was retained with a shuffled tie order shared across all methods. All inference uses the identical rows, reconstructed class labels for the class-mean control, and common study-blind query/reference permutations. The cosine matcher sees features and template slots. True chemical identity is used to construct the paired dataset and subsequently to score its predictions. [Input transform and predictions](transfer.py)

## Reproduction and rights

Use the Python environment from the olfactory reliability experiment and the source checkout pinned to DoOR.data `db323a496577c4b4a72b5c2fcd1859e07521ffb5`. From the repository root:

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export PYTHONPATH=.:flybrain/demos/fly-nose/src:flybrain/packages/flybrain-data/src
py=(uv run --no-project --python 3.12 --with scipy --with pandas --with pyarrow python)
pkg=fly_nose_io.competition.cross_study
"${py[@]}" -m "$pkg.screen" /tmp/flynose-door-source
"${py[@]}" -m "$pkg.transfer" --source /tmp/flynose-door-source
python -m "$pkg.verify_primary" /tmp/flynose-hallem-tables-primary.pdf
```

The extracted tables adapt the DoOR.data project of Daniel Münch, C. Giovanni Galizia and contributors. Source numerical changes include subtraction of channel-specific spontaneous activity, selection of complete entries, joining by InChIKey and splitting labels by publication. The measured and overlap tables retain CC BY-SA 4.0. The study observations originate with Elissa Hallem and John Carlson (2006) and Scott Kreher, Dennis Mathew, Junhyong Kim and John Carlson (2008). [DoOR.data source and license](https://github.com/ropensci/DoOR.data/blob/db323a496577c4b4a72b5c2fcd1859e07521ffb5/DESCRIPTION) · [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) · [Original 2006 study](https://doi.org/10.1016/j.cell.2006.01.050) · [Original 2008 study](https://doi.org/10.1016/j.neuron.2008.06.010)
