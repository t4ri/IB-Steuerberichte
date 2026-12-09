import os
import sys
import traceback
from datetime import datetime

import report


path = '.'


def trace(info, res=False):
    global path
    try:
        text = str(info).replace("\n", ";")
        mode = 'w' if res else 'a+'
        with open(os.path.join(path, 'pytrace.log'), mode) as file:
            file.write(datetime.now().strftime("%d.%m.%y-%H:%M:%S ") + text + "\n")
    except Exception:
        return


def _job_path(job_id):
    if not isinstance(job_id, str) or len(job_id) == 0:
        raise ValueError('syserr: ung&uuml;ltige Job-ID')
    if job_id in ('.', '..') or os.path.isabs(job_id):
        raise ValueError('syserr: ung&uuml;ltige Job-ID')
    if '/' in job_id or '\\' in job_id:
        raise ValueError('syserr: ung&uuml;ltige Job-ID')
    base = os.path.realpath(os.path.abspath('.'))
    job_path = os.path.realpath(os.path.abspath(os.path.join(base, job_id)))
    if os.path.dirname(job_path) != base:
        raise ValueError('syserr: ung&uuml;ltige Job-ID')
    return job_path


def _read_parameters(job_path):
    parameter_file = os.path.join(job_path, 'id.txt')
    try:
        with open(parameter_file, 'r') as file:
            line = file.readline()
    except (OSError, PermissionError):
        raise ValueError('syserr: Jobparameter konnten nicht gelesen werden')

    if len(line) == 0:
        raise ValueError('syserr: Jobparameter fehlen')
    fields = line.rstrip('\r\n').split(',')
    if len(fields) not in (7, 8):
        raise ValueError('syserr: ung&uuml;ltiges Jobparameterformat')
    return line, fields


def _print_value_error(err):
    message = str(err)
    if message.startswith('cuserr:') or message.startswith('syserr:'):
        print(message)
    else:
        print('syserr: unerwarteter interner Fehler')


def main(argv=None):
    global path
    args = sys.argv if argv is None else argv
    failed = True
    print('sysinfo: python started')
    try:
        if len(args) < 2:
            raise ValueError('syserr: zu wenig Parameter')

        job_id = args[1]
        path = _job_path(job_id)
        trace('start converting', True)

        line, fields = _read_parameters(path)
        if len(fields) == 7:
            name, email, year_text, ppa, ppw, fueb, stat = fields
            excel = 'no'
        else:
            name, email, year_text, ppa, ppw, fueb, stat, excel = fields
        print('sysparam:', line, end='' if line.endswith(('\n', '\r')) else '\n')
        trace(
            'parameters year=' + year_text + ', ppReport=' + ppa +
            ', ppErtragsWechsel=' + ppw + ', fuDisable=' + fueb +
            ', statistic=' + stat + ', excel=' + excel)

        if len(year_text) == 0:
            raise ValueError('syserr: kein Jahr gefunden')
        try:
            year = int(year_text)
        except ValueError:
            raise ValueError('syserr: ung&uuml;ltiges Jahr')
        if year <= 0:
            raise ValueError('syserr: kein Jahr gefunden')

        kwargs = {}
        if len(ppa) > 0:
            kwargs['ppReport'] = ppa
        if len(ppw) > 0:
            kwargs['ppErtragsWechsel'] = ppw == 'yes'
        if len(fueb) > 0:
            kwargs['fuDisable'] = fueb == '0'
        if len(stat) > 0:
            kwargs['statistic'] = stat
        if len(excel) > 0:
            kwargs['xlsReport'] = excel

        print('sysinfo: year', year)
        report.createReport(job_id, year, **kwargs)
        failed = False
    except ValueError as err:
        _print_value_error(err)
        trace('ValueError: ' + repr(err))
        if not (str(err).startswith('cuserr:') or str(err).startswith('syserr:')):
            trace(traceback.format_exc())
    except Exception as err:
        print('syserr: unerwarteter interner Fehler')
        trace('Exception: ' + repr(err))
        trace(traceback.format_exc())
    finally:
        if failed:
            print('fail:fin')
            trace('fail:fin')
        else:
            print('ok:fin')
            trace('ok')


if __name__ == '__main__':
    main()
