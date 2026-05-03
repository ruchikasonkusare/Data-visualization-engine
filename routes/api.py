from flask import Blueprint, request, jsonify, send_file
from werkzeug.utils import secure_filename
import os, uuid, traceback
from core.analyzer import DataAnalyzer
from core.cleaner import DataCleaner
from core.pdf_gen import PDFGenerator

api_bp = Blueprint('api', __name__)

ALLOWED = {'csv', 'json', 'tsv', 'xlsx', 'xls'}
SESSIONS = {}   # in-memory session store (replace with Redis in prod)

def allowed(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED

@api_bp.route('/upload', methods=['POST'])
def upload():
    try:
        if 'file' not in request.files:
            return jsonify({'error': 'No file provided'}), 400
        f = request.files['file']
        if not f.filename or not allowed(f.filename):
            return jsonify({'error': 'Invalid file type. Use CSV, JSON, TSV, or Excel.'}), 400

        session_id = str(uuid.uuid4())
        filename = secure_filename(f.filename)
        filepath = os.path.join('uploads', f'{session_id}_{filename}')
        f.save(filepath)

        analyzer = DataAnalyzer(filepath)
        cleaner  = DataCleaner(analyzer.df_raw)
        result   = cleaner.clean()

        SESSIONS[session_id] = {
            'filepath': filepath,
            'df_raw':   analyzer.df_raw,
            'df_clean': result['df'],
            'log':      result['log'],
            'stats':    analyzer.compute_stats(result['df']),
        }

        return jsonify({
            'session_id': session_id,
            'filename': filename,
            'summary': build_summary(SESSIONS[session_id]),
        })
    except Exception as e:
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


@api_bp.route('/demo/<n>', methods=['GET'])
def demo(n):
    try:
        from core.demo_data import generate
        df_raw = generate(n)
        if df_raw is None:
            return jsonify({'error': 'Unknown demo'}), 400

        session_id = str(uuid.uuid4())
        cleaner = DataCleaner(df_raw)
        result  = cleaner.clean()
        from core.analyzer import DataAnalyzer
        stats   = DataAnalyzer.compute_stats_df(result['df'])

        SESSIONS[session_id] = {
            'filepath': None,
            'df_raw':   df_raw,
            'df_clean': result['df'],
            'log':      result['log'],
            'stats':    stats,
        }

        return jsonify({
            'session_id': session_id,
            'filename': f'{n}_demo.csv',
            'summary': build_summary(SESSIONS[session_id]),
        })
    except Exception as e:
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


@api_bp.route('/analysis/<session_id>', methods=['GET'])
def analysis(session_id):
    sess = SESSIONS.get(session_id)
    if not sess:
        return jsonify({'error': 'Session not found'}), 404
    return jsonify(build_summary(sess))


@api_bp.route('/chart/<session_id>', methods=['POST'])
def chart(session_id):
    """Return chart data (JSON for Chart.js) for requested chart type."""
    sess = SESSIONS.get(session_id)
    if not sess:
        return jsonify({'error': 'Session not found'}), 404
    try:
        body    = request.json or {}
        ctype   = body.get('type', '1col')
        df      = sess['df_clean']
        stats   = sess['stats']
        from core.chart_builder import ChartBuilder
        cb      = ChartBuilder(df, stats)
        charts  = cb.build(ctype)
        return jsonify({'charts': charts})
    except Exception as e:
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


@api_bp.route('/pdf/<session_id>', methods=['GET'])
def pdf(session_id):
    sess = SESSIONS.get(session_id)
    if not sess:
        return jsonify({'error': 'Session not found'}), 404
    try:
        gen  = PDFGenerator(sess)
        path = gen.generate()
        return send_file(path, as_attachment=True,
                         download_name='EDA_Pro_Report.pdf',
                         mimetype='application/pdf')
    except Exception as e:
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


@api_bp.route('/download-csv/<session_id>', methods=['GET'])
def download_csv(session_id):
    sess = SESSIONS.get(session_id)
    if not sess:
        return jsonify({'error': 'Session not found'}), 404
    import io
    buf = io.BytesIO()
    sess['df_clean'].to_csv(buf, index=False)
    buf.seek(0)
    return send_file(buf, as_attachment=True,
                     download_name='cleaned_data.csv',
                     mimetype='text/csv')


def build_summary(sess):
    df_raw   = sess['df_raw']
    df_clean = sess['df_clean']
    stats    = sess['stats']
    log      = sess['log']

    return {
        'raw_rows':   len(df_raw),
        'clean_rows': len(df_clean),
        'columns':    list(df_clean.columns),
        'col_count':  len(df_clean.columns),
        'log':        log,
        'stats':      stats,
        'duplicates_removed': next((l['count'] for l in log if l['type'] == 'dup'), 0),
        'nulls_imputed':      sum(l['count'] for l in log if l['type'] == 'impute'),
        'numeric_cols':  [c for c,v in stats.items() if v['dtype'] in ('numeric','ordinal')],
        'cat_cols':      [c for c,v in stats.items() if v['dtype'] == 'categorical'],
    }
