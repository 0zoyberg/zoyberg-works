import sys,os; sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import finish as F; a=[int(x) for x in sys.argv[sys.argv.index('--')+1].split(',')]; F.sheet(range(*a[:3]),a[3],os.path.join(F.HERE,'tests/look.png'),F.clay,a[4])
