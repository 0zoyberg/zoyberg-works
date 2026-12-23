import sys; sys.path.insert(0,'src')
import setting as S, crane as C
for f in (S.cathedral,S.trench,S.ground,lambda:S.grass_patch(1),lambda:S.cypress(1),lambda:S.broad(1),lambda:S.hedge(20),lambda:S.house(14,10,9,3,6),S.hills,C.carrier,C.boom,C.jib,C.hook):
    a=f().arrays(); print(len(a[0]),a[0].min(0).round(1),a[0].max(0).round(1))
print(C.HEAD,C.FOOT); S.person(1)
