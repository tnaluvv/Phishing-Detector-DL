"""Research evidence for the local run currently selected by the application."""
import altair as alt
import pandas as pd
import streamlit as st

from phishing_detector.external_report import load_external_reports
from phishing_detector.research_reports import load_research_report
from phishing_detector.web_ui import configured_model_path, page_intro


page_intro('THE RESEARCH', 'Evidence behind the estimate.',
           'Compare the models, inspect the results, and understand what a prediction can tell you.')

model_path = configured_model_path()
try:
    report = load_research_report(model_path)
except ValueError as exc:
    st.info(str(exc), icon=':material/info:')
    st.caption('You can still explore the home page. Experiment results appear here once a local training run is available.')
    st.stop()

names = {
    'dummy': 'Majority baseline', 'logistic_regression': 'Logistic Regression',
    'random_forest': 'Random Forest', 'gradient_boosting': 'Gradient Boosting',
}
selected = names.get(report['model_name'], report['model_name'])

if report['synthetic']:
    st.warning('Synthetic demonstration data — these scores test the software and do not measure real-world phishing detection.',
               icon=':material/science:')

with st.container(key='research-summary', border=True):
    selected_col, train_col, validation_col, test_col = st.columns([1.5, 1, 1, 1])
    selected_col.metric('Selected model', selected)
    train_col.metric('Training URLs', f"{report['split_counts']['train']:,}")
    validation_col.metric('Validation URLs', f"{report['split_counts']['validation']:,}")
    test_col.metric('Held-out test URLs', f"{report['split_counts']['test']:,}")
    st.caption('Registered-domain groups are separated across partitions. Model selection uses validation F1; the test partition is evaluated separately.')

st.subheader('Model comparison')
st.caption('VALIDATION SET · Phishing is the positive class. Higher F1 indicates a better balance of precision and recall on this partition.')
rows = [
    {'Model': names.get(name, name), 'F1': result['f1'],
     'Precision': result['precision'], 'Recall': result['recall'],
     'Accuracy': result['accuracy'], 'Selected': name == report['model_name']}
    for name, result in report['validation'].items()
]
comparison = pd.DataFrame(rows)
chart = (alt.Chart(comparison).mark_bar(cornerRadiusEnd=5, size=26).encode(
    x=alt.X('F1:Q', scale=alt.Scale(domain=[0, 1]), axis=alt.Axis(format='.0%', title=None)),
    y=alt.Y('Model:N', sort='-x', axis=alt.Axis(title=None, labelLimit=180)),
    color=alt.condition(alt.datum.Selected, alt.value('#55dfbd'), alt.value('#456370')),
    tooltip=[alt.Tooltip('Model:N'), alt.Tooltip('F1:Q', format='.3f'),
             alt.Tooltip('Precision:Q', format='.3f'), alt.Tooltip('Recall:Q', format='.3f')],
).properties(height=max(180, len(rows) * 48)).configure_view(strokeWidth=0))
st.altair_chart(chart, width='stretch')
st.dataframe(comparison.drop(columns='Selected'), hide_index=True, width='stretch',
             column_config={name: st.column_config.NumberColumn(format='%.3f')
                            for name in ('F1', 'Precision', 'Recall', 'Accuracy')})

st.divider()
st.subheader('Internal held-out test results')
for note in report['notes']:
    st.info(note, icon=':material/info:')
test = report['test']
if test is not None:
    st.caption(f'{selected} · {test["n_records"]:,} held-out URLs · These are dataset-level results, not confidence scores for an individual link.')
    for column, label, key in zip(st.columns(4), ['Accuracy', 'Precision', 'Recall', 'F1 score'],
                                  ['accuracy', 'precision', 'recall', 'f1']):
        column.metric(label, f'{test[key]:.1%}')
    matrix = pd.DataFrame(test['confusion_matrix'],
                          index=['Actually legitimate', 'Actually phishing'],
                          columns=['Predicted legitimate', 'Predicted phishing'])
    st.dataframe(matrix, width='stretch')
    false_positives = test['confusion_matrix'][0][1]
    false_negatives = test['confusion_matrix'][1][0]
    st.caption(f'{false_positives:,} legitimate URLs were flagged; {false_negatives:,} phishing URLs were missed. Rows show the actual class; columns show the model prediction.')
    if test['unsupported_records']:
        st.warning(f"These are raw classifier scores. The checker would abstain on {test['unsupported_records']:,} test URLs because their URL category lacks training support.")

st.divider()
st.subheader('External evaluation')
cohorts, unavailable = load_external_reports(model_path)
if unavailable:
    st.warning('Some external results could not be verified against this model and its recorded split.')
if not cohorts:
    st.caption('Results appear here after a published external evaluation is available for this model.')
else:
    if len(cohorts) > 1:
        cohort_name = st.selectbox('External sample', list(cohorts))
    else:
        cohort_name = next(iter(cohorts))
    cohort = cohorts[cohort_name]
    totals = cohort['overall']
    st.caption(f"Sample {cohort_name} · {totals['n_records']:,} URLs evaluated with the frozen {selected} model.")
    detected, flagged, coverage = st.columns(3)
    detected.metric('Phishing detected', f"{totals['true_positives'] / totals['phishing']:.1%}",
                    help='Share of all labelled phishing URLs that received a phishing verdict.')
    flagged.metric('Legitimate URLs flagged', f"{totals['false_positives'] / totals['legitimate']:.1%}",
                   help='Share of all labelled legitimate URLs that received a phishing verdict.')
    coverage.metric('Verdicts issued', f"{totals['coverage']:.1%}",
                    help='Share of all evaluated URLs with a legitimate or phishing verdict.')

    outcomes = pd.DataFrame({
        'Reference label': ['Legitimate', 'Phishing'],
        'Likely legitimate': [totals['true_negatives'], totals['false_negatives']],
        'Potential phishing': [totals['false_positives'], totals['true_positives']],
        'Inconclusive': [totals['inconclusive_legitimate'], totals['inconclusive_phishing']],
    })
    st.dataframe(outcomes, hide_index=True, width='stretch')
    st.caption('Detection and false alarm rates use every eligible URL of the corresponding class, including inconclusive cases.')

    with st.expander('Sample sources and URL structure'):
        provenance = pd.DataFrame([{
            'Source': row['source'],
            'Reference label': 'Phishing' if row['label'] else 'Legitimate',
            'URLs': row['n_records'],
            'First observation': row['first_observed'],
            'Last observation': row['last_observed'],
        } for row in cohort['sources']])
        st.dataframe(provenance, hide_index=True, width='stretch')
        excluded = cohort['exclusions']
        st.caption(
            f"{cohort['input_rows']:,} input rows. Exclusions: {excluded['duplicates']:,} duplicates, "
            f"{excluded['conflicts']:,} conflicting labels, {excluded['overlap']:,} previous-split "
            f"domain overlaps and {excluded['reserved']:,} reserved-domain rows."
        )
        categories = []
        for key, label in [('root', 'Root'), ('path', 'Path without query'), ('query', 'With query')]:
            group = cohort['by_category'][key]
            categories.append({
                'URL structure': label, 'Phishing': group['phishing'], 'Detected': group['true_positives'],
                'Legitimate': group['legitimate'], 'False alarms': group['false_positives'],
                'Inconclusive': group['inconclusive_phishing'] + group['inconclusive_legitimate'],
            })
        st.dataframe(pd.DataFrame(categories), hide_index=True, width='stretch')
    st.caption('These rates describe the selected sources, regions and URL structures. Their mix can differ from everyday browsing.')

with st.container(key='research-limitations', border=True):
    st.subheader('What these results mean')
    st.write('The detector studies the URL string. It does not open a website, inspect its content, or prove that a link is safe.')
    st.write('Historical datasets can contain collection biases, and modern phishing can look different. Domain separation reduces leakage but does not remove every shared campaign or template.')
    st.caption('A research prototype · No safety guarantee · No live reputation lookup')
