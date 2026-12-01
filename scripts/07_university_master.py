#!/usr/bin/env python3
"""전국 4년제 대학 마스터 목록 → data/university_master.json

출처
  · 한국대학교육협의회 회원대학 현황(2026-12-01 조회) — 4년제 회원대학 197개교의 대학명·설립구분·지역·홈페이지
  · 대교협 회원이 아닌 과학기술원 5개교(KAIST·GIST·UNIST·DGIST·한국에너지공과대학교)
  · 대교협 2028 자료집이 캠퍼스를 따로 다룬 4개 캠퍼스(강원대 삼척·도계, 한양대 ERICA, 건국대 글로컬, 단국대 천안)

2026년 대학정보공시 기준 4년제 일반·교육대학은 192개교(일반 182·교육 10)이고,
대교협 회원대학은 사관학교·경찰대·한국예술종합학교·방송통신대까지 포함해 197개교다.
로드맵의 '198개교'는 2013년 교육기본통계 기준 근사치이므로, 이 목록은 **실제 확인된 206개교**를
수록하고 기준과 차이를 PARSE_REPORT.md에 적는다.
"""
import json
import os

BASE = os.path.dirname(os.path.abspath(__file__)) + '/..'
OUT = os.path.join(BASE, 'data', 'university_master.json')

# (대학명, 설립구분, 지역, 홈페이지) — 대교협 회원대학 현황
MEMBERS = [
    ('가야대학교', '사립', '경상남도', 'http://www.kaya.ac.kr'),
    ('가천대학교', '사립', '경기도', 'http://www.gachon.ac.kr'),
    ('가톨릭관동대학교', '사립', '강원특별자치도', 'http://www.cku.ac.kr'),
    ('가톨릭꽃동네대학교', '사립', '충청북도', 'http://www.kkot.ac.kr'),
    ('가톨릭대학교', '사립', '경기도', 'http://www.catholic.ac.kr'),
    ('감리교신학대학교', '사립', '서울특별시', 'http://www.mtu.ac.kr'),
    ('강남대학교', '사립', '경기도', 'http://www.kangnam.ac.kr'),
    ('강서대학교', '사립', '서울특별시', 'http://kcu.ac.kr'),
    ('강원대학교', '국립', '강원특별자치도', 'http://www.kangwon.ac.kr/'),
    ('건국대학교', '사립', '서울특별시', 'http://www.konkuk.ac.kr'),
    ('건양대학교', '사립', '충청남도', 'http://www.konyang.ac.kr'),
    ('경기대학교', '사립', '경기도', 'http://www.kyonggi.ac.kr'),
    ('경남대학교', '사립', '경상남도', 'http://www.kyungnam.ac.kr'),
    ('경동대학교', '사립', '강원특별자치도', 'https://www.kduniv.ac.kr/kor/Main.do'),
    ('경북대학교', '국립', '대구광역시', 'http://www.knu.ac.kr'),
    ('경상국립대학교', '국립', '경상남도', 'http://www.gnu.ac.kr'),
    ('경성대학교', '사립', '부산광역시', 'http://ks.ac.kr'),
    ('경운대학교', '사립', '경상북도', 'http://www.ikw.ac.kr'),
    ('경인교육대학교', '국립', '인천광역시', 'http://www.ginue.ac.kr'),
    ('경일대학교', '사립', '경상북도', 'http://www.kiu.ac.kr'),
    ('경찰대학', '국립', '충청남도', 'http://www.police.ac.kr'),
    ('경희대학교', '사립', '서울특별시', 'http://www.khu.ac.kr'),
    ('계명대학교', '사립', '대구광역시', 'http://www.kmu.ac.kr'),
    ('고려대학교', '사립', '서울특별시', 'http://www.korea.ac.kr'),
    ('고신대학교', '사립', '부산광역시', 'http://www.kosin.ac.kr'),
    ('공군사관학교', '국립', '충청북도', 'http://www.afa.ac.kr'),
    ('공주교육대학교', '국립', '충청남도', 'http://www.gjue.ac.kr'),
    ('광신대학교', '사립', '광주광역시', 'http://www.kwangshin.ac.kr'),
    ('광운대학교', '사립', '서울특별시', 'http://www.kw.ac.kr'),
    ('광주가톨릭대학교', '사립', '전라남도', 'http://www.gjcatholic.ac.kr'),
    ('광주교육대학교', '국립', '광주광역시', 'http://www.gnue.ac.kr'),
    ('광주대학교', '사립', '광주광역시', 'http://www.gwangju.ac.kr'),
    ('광주여자대학교', '사립', '광주광역시', 'http://www.kwu.ac.kr'),
    ('국군간호사관학교', '국립', '대전광역시', 'https://www.kafna.ac.kr/'),
    ('국립경국대학교', '국립', '경상북도', 'https://www.gknu.ac.kr/'),
    ('국립공주대학교', '국립', '충청남도', 'http://www.kongju.ac.kr'),
    ('국립군산대학교', '국립', '전북특별자치도', 'http://kunsan.ac.kr'),
    ('국립금오공과대학교', '국립', '경상북도', 'http://www.kumoh.ac.kr'),
    ('국립목포대학교', '국립', '전라남도', 'http://www.mokpo.ac.kr'),
    ('국립목포해양대학교', '국립', '전라남도', 'http://www.mmu.ac.kr'),
    ('국립부경대학교', '국립', '부산광역시', 'http://www.pknu.ac.kr'),
    ('국립순천대학교', '국립', '전라남도', 'http://www.sunchon.ac.kr'),
    ('국립창원대학교', '국립', '경상남도', 'http://www.changwon.ac.kr'),
    ('국립한국교통대학교', '국립', '충청북도', 'http://www.ut.ac.kr'),
    ('국립한국해양대학교', '국립', '부산광역시', 'https://www.kmou.ac.kr/'),
    ('국립한밭대학교', '국립', '대전광역시', 'http://www.hanbat.ac.kr'),
    ('국민대학교', '사립', '서울특별시', 'http://www.kookmin.ac.kr'),
    ('극동대학교', '사립', '충청북도', 'http://www.kdu.ac.kr'),
    ('금강대학교', '사립', '충청남도', 'http://www.ggu.ac.kr'),
    ('김천대학교', '사립', '경상북도', 'http://www.gimcheon.ac.kr'),
    ('나사렛대학교', '사립', '충청남도', 'http://www.kornu.ac.kr'),
    ('남부대학교', '사립', '광주광역시', 'http://www.nambu.ac.kr'),
    ('남서울대학교', '사립', '충청남도', 'http://www.nsu.ac.kr'),
    ('단국대학교', '사립', '경기도', 'https://www.dankook.ac.kr/web/kor'),
    ('대구가톨릭대학교', '사립', '경상북도', 'http://www.cu.ac.kr'),
    ('대구교육대학교', '국립', '대구광역시', 'http://www.dnue.ac.kr'),
    ('대구대학교', '사립', '경상북도', 'http://www.daegu.ac.kr'),
    ('대구예술대학교', '사립', '경상북도', 'http://www.dgau.ac.kr'),
    ('대구한의대학교', '사립', '경상북도', 'http://www.dhu.ac.kr'),
    ('대신대학교', '사립', '경상북도', 'http://www.daeshin.ac.kr'),
    ('대전가톨릭대학교', '사립', '세종특별자치시', 'http://dcatholic.ac.kr'),
    ('대전대학교', '사립', '대전광역시', 'http://www.dju.ac.kr'),
    ('대전신학대학교', '사립', '대전광역시', 'http://www.daejeon.ac.kr'),
    ('대진대학교', '사립', '경기도', 'http://www.daejin.ac.kr'),
    ('덕성여자대학교', '사립', '서울특별시', 'http://www.duksung.ac.kr'),
    ('동국대학교', '사립', '서울특별시', 'http://www.dongguk.edu'),
    ('동덕여자대학교', '사립', '서울특별시', 'http://www.dongduk.ac.kr'),
    ('동명대학교', '사립', '부산광역시', 'http://tu.ac.kr'),
    ('동서대학교', '사립', '부산광역시', 'http://www.dongseo.ac.kr'),
    ('동신대학교', '사립', '전라남도', 'http://www.dsu.ac.kr'),
    ('동아대학교', '사립', '부산광역시', 'http://www.donga.ac.kr'),
    ('동양대학교', '사립', '경상북도', 'http://www.dyu.ac.kr'),
    ('동의대학교', '사립', '부산광역시', 'http://www.deu.ac.kr'),
    ('루터대학교', '사립', '경기도', 'http://www.ltu.ac.kr'),
    ('명지대학교', '사립', '서울특별시', 'http://www.mju.ac.kr'),
    ('목원대학교', '사립', '대전광역시', 'http://www.mokwon.ac.kr'),
    ('목포가톨릭대학교', '사립', '전라남도', 'http://www.mcu.ac.kr'),
    ('배재대학교', '사립', '대전광역시', 'http://www.pcu.ac.kr'),
    ('백석대학교', '사립', '충청남도', 'http://www.bu.ac.kr'),
    ('부산가톨릭대학교', '사립', '부산광역시', 'http://www.cup.ac.kr'),
    ('부산교육대학교', '국립', '부산광역시', 'http://www.bnue.ac.kr'),
    ('부산대학교', '국립', '부산광역시', 'http://www.pusan.ac.kr'),
    ('부산외국어대학교', '사립', '부산광역시', 'http://www.bufs.ac.kr'),
    ('부산장신대학교', '사립', '경상남도', 'http://www.bpu.ac.kr'),
    ('삼육대학교', '사립', '서울특별시', 'http://www.syu.ac.kr'),
    ('상명대학교', '사립', '서울특별시', 'http://www.smu.ac.kr'),
    ('상지대학교', '사립', '강원특별자치도', 'http://www.sangji.ac.kr'),
    ('서강대학교', '사립', '서울특별시', 'http://www.sogang.ac.kr'),
    ('서경대학교', '사립', '서울특별시', 'http://www.skuniv.ac.kr'),
    ('서울과학기술대학교', '국립', '서울특별시', 'http://www.seoultech.ac.kr'),
    ('서울교육대학교', '국립', '서울특별시', 'http://www.snue.ac.kr'),
    ('서울기독대학교', '사립', '서울특별시', 'http://www.scu.ac.kr'),
    ('서울대학교', '국립', '서울특별시', 'http://www.snu.ac.kr'),
    ('서울시립대학교', '공립', '서울특별시', 'http://www.uos.ac.kr'),
    ('서울신학대학교', '사립', '경기도', 'http://www.stu.ac.kr'),
    ('서울여자대학교', '사립', '서울특별시', 'http://www.swu.ac.kr'),
    ('서울장신대학교', '사립', '경기도', 'http://www.sjs.ac.kr'),
    ('서울한영대학교', '사립', '서울특별시', 'https://www.shyu.ac.kr/'),
    ('서원대학교', '사립', '충청북도', 'http://www.seowon.ac.kr'),
    ('선문대학교', '사립', '충청남도', 'http://www.sunmoon.ac.kr'),
    ('성결대학교', '사립', '경기도', 'https://www.sungkyul.ac.kr/'),
    ('성공회대학교', '사립', '서울특별시', 'http://www.skhu.ac.kr'),
    ('성균관대학교', '사립', '서울특별시', 'http://www.skku.edu'),
    ('성신여자대학교', '사립', '서울특별시', 'http://www.sungshin.ac.kr'),
    ('세명대학교', '사립', '충청북도', 'http://www.semyung.ac.kr'),
    ('세종대학교', '사립', '서울특별시', 'http://www.sejong.ac.kr'),
    ('세한대학교', '사립', '전라남도', 'http://www.sehan.ac.kr'),
    ('송원대학교', '사립', '광주광역시', 'http://www.songwon.ac.kr'),
    ('수원가톨릭대학교', '사립', '경기도', 'http://www.suwoncatholic.ac.kr'),
    ('수원대학교', '사립', '경기도', 'http://suwon.ac.kr'),
    ('숙명여자대학교', '사립', '서울특별시', 'http://www.sookmyung.ac.kr/'),
    ('순천향대학교', '사립', '충청남도', 'http://www.sch.ac.kr'),
    ('숭실대학교', '사립', '서울특별시', 'http://www.ssu.ac.kr'),
    ('신경주대학교', '사립', '경상북도', 'https://sgu.ac.kr/'),
    ('신라대학교', '사립', '부산광역시', 'http://www.silla.ac.kr'),
    ('신한대학교', '사립', '경기도', 'http://www.shinhan.ac.kr'),
    ('아신대학교', '사립', '경기도', 'https://www.acts.ac.kr/'),
    ('아주대학교', '사립', '경기도', 'http://www.ajou.ac.kr'),
    ('안양대학교', '사립', '경기도', 'http://www.anyang.ac.kr'),
    ('연세대학교', '사립', '서울특별시', 'http://www.yonsei.ac.kr'),
    ('영남대학교', '사립', '경상북도', 'http://www.yu.ac.kr'),
    ('영남신학대학교', '사립', '경상북도', 'http://www.ytus.ac.kr'),
    ('영산대학교', '사립', '경상남도', 'http://www.ysu.ac.kr'),
    ('영산선학대학교', '사립', '전라남도', 'http://www.youngsan.ac.kr'),
    ('예수대학교', '사립', '전북특별자치도', 'http://www.jesus.ac.kr'),
    ('예원예술대학교', '사립', '전북특별자치도', 'http://www.yewon.ac.kr'),
    ('용인대학교', '사립', '경기도', 'http://www.yongin.ac.kr'),
    ('우석대학교', '사립', '전북특별자치도', 'http://www.woosuk.ac.kr'),
    ('우송대학교', '사립', '대전광역시', 'http://www.wsu.ac.kr'),
    ('울산대학교', '사립', '울산광역시', 'http://www.ulsan.ac.kr'),
    ('원광대학교', '사립', '전북특별자치도', 'https://www.wku.ac.kr/'),
    ('위덕대학교', '사립', '경상북도', 'http://www.uu.ac.kr'),
    ('유원대학교', '사립', '충청북도', 'https://www.u1.ac.kr/'),
    ('육군사관학교', '국립', '서울특별시', 'http://www.kma.ac.kr'),
    ('을지대학교', '사립', '대전광역시', 'http://www.eulji.ac.kr'),
    ('이화여자대학교', '사립', '서울특별시', 'http://www.ewha.ac.kr'),
    ('인제대학교', '사립', '경상남도', 'http://www.inje.ac.kr'),
    ('인천가톨릭대학교', '사립', '인천광역시', 'http://www.iccu.ac.kr'),
    ('인천대학교', '국립', '인천광역시', 'https://www.inu.ac.kr/'),
    ('인하대학교', '사립', '인천광역시', 'http://www.inha.ac.kr'),
    ('장로회신학대학교', '사립', '서울특별시', 'http://www.pcts.ac.kr'),
    ('전남대학교', '국립', '광주광역시', 'http://www.chonnam.ac.kr'),
    ('전북대학교', '국립', '전북특별자치도', 'http://www.jbnu.ac.kr'),
    ('전주교육대학교', '국립', '전북특별자치도', 'http://www.jnue.kr'),
    ('전주대학교', '사립', '전북특별자치도', 'http://www.jj.ac.kr'),
    ('제주국제대학교', '사립', '제주특별자치도', 'http://www.jeju.ac.kr'),
    ('제주대학교', '국립', '제주특별자치도', 'http://www.jejunu.ac.kr'),
    ('조선대학교', '사립', '광주광역시', 'http://chosun.ac.kr'),
    ('중부대학교', '사립', '충청남도', 'http://www.joongbu.ac.kr'),
    ('중앙대학교', '사립', '서울특별시', 'http://www.cau.ac.kr'),
    ('중앙승가대학교', '사립', '경기도', 'http://www.sangha.ac.kr'),
    ('중원대학교', '사립', '충청북도', 'http://www.jwu.ac.kr'),
    ('진주교육대학교', '국립', '경상남도', 'http://www.cue.ac.kr'),
    ('차의과학대학교', '사립', '경기도', 'http://www.cha.ac.kr'),
    ('창신대학교', '사립', '경상남도', 'http://www.cs.ac.kr'),
    ('청운대학교', '사립', '충청남도', 'http://www.chungwoon.ac.kr'),
    ('청주교육대학교', '국립', '충청북도', 'http://www.cje.ac.kr'),
    ('청주대학교', '사립', '충청북도', 'http://www.cju.ac.kr'),
    ('초당대학교', '사립', '전라남도', 'https://www.cdu.ac.kr/'),
    ('총신대학교', '사립', '서울특별시', 'http://www.chongshin.ac.kr'),
    ('추계예술대학교', '사립', '서울특별시', 'http://www.chugye.ac.kr'),
    ('춘천교육대학교', '국립', '강원특별자치도', 'http://www.cnue.ac.kr'),
    ('충남대학교', '국립', '대전광역시', 'http://www.cnu.ac.kr'),
    ('충북대학교', '국립', '충청북도', 'http://www.chungbuk.ac.kr'),
    ('칼빈대학교', '사립', '경기도', 'http://www.calvin.ac.kr'),
    ('평택대학교', '사립', '경기도', 'http://www.ptu.ac.kr'),
    ('포항공과대학교', '사립', '경상북도', 'http://www.postech.ac.kr'),
    ('한경국립대학교', '국립', '경기도', 'http://www.hknu.ac.kr'),
    ('한국공학대학교', '사립', '경기도', 'http://www.kpu.ac.kr'),
    ('한국교원대학교', '국립', '충청북도', 'http://www.knue.ac.kr'),
    ('한국기술교육대학교', '사립', '충청남도', 'http://www.koreatech.ac.kr'),
    ('한국방송통신대학교', '국립', '서울특별시', 'http://www.knou.ac.kr'),
    ('한국성서대학교', '사립', '서울특별시', 'http://www.bible.ac.kr'),
    ('한국예술종합학교', '사립', '서울특별시', ''),
    ('한국외국어대학교', '사립', '서울특별시', 'http://www.hufs.ac.kr'),
    ('한국전통문화대학교', '국립', '충청남도', 'http://www.nuch.ac.kr'),
    ('한국체육대학교', '국립', '서울특별시', 'http://www.knsu.ac.kr/'),
    ('한국침례신학대학교', '사립', '대전광역시', 'http://www.kbtus.ac.kr'),
    ('한국항공대학교', '사립', '경기도', 'http://www.kau.ac.kr'),
    ('한남대학교', '사립', '대전광역시', 'http://www.hannam.ac.kr'),
    ('한동대학교', '사립', '경상북도', 'http://www.handong.edu'),
    ('한라대학교', '사립', '강원특별자치도', 'http://www.halla.ac.kr'),
    ('한림대학교', '사립', '강원특별자치도', 'http://www.hallym.ac.kr'),
    ('한서대학교', '사립', '충청남도', 'http://www.hanseo.ac.kr'),
    ('한성대학교', '사립', '서울특별시', 'http://www.hansung.ac.kr'),
    ('한세대학교', '사립', '경기도', 'http://www.hansei.ac.kr'),
    ('한신대학교', '사립', '경기도', 'http://www.hs.ac.kr'),
    ('한양대학교', '사립', '서울특별시', 'http://www.hanyang.ac.kr'),
    ('한일장신대학교', '사립', '전북특별자치도', 'http://www.hanil.ac.kr'),
    ('해군사관학교', '국립', '경상남도', 'http://www.navy.ac.kr'),
    ('협성대학교', '사립', '경기도', 'http://www.uhs.ac.kr'),
    ('호남대학교', '사립', '광주광역시', 'http://www.honam.ac.kr'),
    ('호남신학대학교', '사립', '광주광역시', 'http://www.htus.ac.kr'),
    ('호서대학교', '사립', '충청남도', 'http://www.hoseo.ac.kr'),
    ('호원대학교', '사립', '전북특별자치도', 'http://www.howon.ac.kr'),
    ('홍익대학교', '사립', '서울특별시', 'http://www.hongik.ac.kr/'),
    ('화성의과학대학교', '사립', '경기도', 'https://www.hsmu.ac.kr/'),
]

# 대교협 비회원 4년제 대학(과학기술원) — (대학명, 영문약칭, 설립구분, 지역, 홈페이지)
INSTITUTES = [
    ('한국과학기술원', 'KAIST', '국립', '대전광역시', 'https://www.kaist.ac.kr'),
    ('광주과학기술원', 'GIST', '국립', '광주광역시', 'https://www.gist.ac.kr'),
    ('울산과학기술원', 'UNIST', '국립', '울산광역시', 'https://www.unist.ac.kr'),
    ('대구경북과학기술원', 'DGIST', '국립', '대구광역시', 'https://www.dgist.ac.kr'),
    ('한국에너지공과대학교', 'KENTECH', '국립', '전라남도', 'https://www.kentech.ac.kr'),
]

# 자료집이 따로 다루는 캠퍼스 — (표시 이름, 본교 이름, 캠퍼스, 지역, 홈페이지)
CAMPUSES = [
    ('강원대학교(삼척·도계)', '강원대학교', '삼척·도계', '강원특별자치도', 'https://www.kangwon.ac.kr'),
    ('한양대학교(ERICA)', '한양대학교', 'ERICA', '경기도', 'https://www.hanyang.ac.kr'),
    ('건국대학교(글로컬)', '건국대학교', '글로컬', '충청북도', 'https://www.konkuk.ac.kr'),
    ('단국대학교(천안)', '단국대학교', '천안', '충청남도', 'https://www.dankook.ac.kr'),
]

SIDO = {
    '서울특별시': '서울', '부산광역시': '부산', '대구광역시': '대구', '인천광역시': '인천',
    '광주광역시': '광주', '대전광역시': '대전', '울산광역시': '울산', '세종특별자치시': '세종',
    '경기도': '경기', '강원특별자치도': '강원', '충청북도': '충북', '충청남도': '충남',
    '전북특별자치도': '전북', '전라북도': '전북', '전라남도': '전남', '경상북도': '경북',
    '경상남도': '경남', '제주특별자치도': '제주',
}

SHORT_FIX = {
    '한국과학기술원': 'KAIST', '광주과학기술원': 'GIST', '울산과학기술원': 'UNIST',
    '대구경북과학기술원': 'DGIST', '한국에너지공과대학교': 'KENTECH',
    '한국예술종합학교': '한예종', '한국방송통신대학교': '방송대', '한국교원대학교': '한국교원대',
    '한국체육대학교': '한국체대', '한국기술교육대학교': '한기대', '한국전통문화대학교': '한국전통문화대',
    '포항공과대학교': 'POSTECH', '국립한밭대학교': '한밭대', '국립공주대학교': '공주대',
    '국립군산대학교': '군산대', '국립금오공과대학교': '금오공대', '국립목포대학교': '목포대',
    '국립목포해양대학교': '목포해양대', '국립부경대학교': '부경대', '국립순천대학교': '순천대',
    '국립창원대학교': '창원대', '국립한국교통대학교': '한국교통대', '국립한국해양대학교': '한국해양대',
    '국립경국대학교': '경국대', '한경국립대학교': '한경대', '서울과학기술대학교': '서울과기대',
}


def short_of(name):
    if name in SHORT_FIX:
        return SHORT_FIX[name]
    base = name.replace('대학교', '').replace('대학', '').strip()
    return base + '대' if base else name


def category_of(name, kind):
    if name in ('한국과학기술원', '광주과학기술원', '울산과학기술원', '대구경북과학기술원', '한국에너지공과대학교'):
        return '과학기술원'
    if name.endswith('교육대학교') and '기술교육' not in name:
        return '교육대학'
    if name.endswith('사관학교'):
        return '특수목적대학'
    if name in ('경찰대학', '한국예술종합학교'):
        return '특수목적대학'
    if name == '한국방송통신대학교':
        return '방송통신대학'
    if name in ('청운대학교', '호원대학교'):
        return '산업대학'
    return '일반대학'


def main():
    rows = []
    for name, kind, region, home in MEMBERS:
        rows.append({'name': name, 'campus': '본교', 'baseName': name, 'kind': kind,
                     'category': category_of(name, kind), 'sido': SIDO.get(region, region),
                     'region': region, 'home': home, 'member': True})
    for name, short, kind, region, home in INSTITUTES:
        rows.append({'name': name, 'campus': '본교', 'baseName': name, 'kind': kind,
                     'category': '과학기술원', 'sido': SIDO.get(region, region),
                     'region': region, 'home': home, 'member': False})
    for disp, base_name, campus, region, home in CAMPUSES:
        src = next((r for r in rows if r['name'] == base_name), None)
        rows.append({'name': disp, 'campus': campus, 'baseName': base_name,
                     'kind': src['kind'] if src else '사립',
                     'category': src['category'] if src else '일반대학',
                     'sido': SIDO.get(region, region), 'region': region,
                     'home': home, 'member': True})
    for r in rows:                     # 본교 캠퍼스 이름 보정
        if r['name'] == '강원대학교':
            r['campus'] = '춘천'
        elif r['name'] == '한양대학교':
            r['campus'] = '서울'
        elif r['name'] == '건국대학교':
            r['campus'] = '서울'
        elif r['name'] == '단국대학교':
            r['campus'] = '죽전'
    rows.sort(key=lambda r: r['name'])
    for i, r in enumerate(rows, 1):
        r['id'] = 'U%04d' % i
        r['short'] = short_of(r['name'])
        r['campus'] = r.get('campus') or '본교'
    meta = {
        'generatedAt': '2026-12-01',
        'source': '한국대학교육협의회 회원대학 현황(2026-12-01 조회) + 대교협 비회원 과학기술원 5개교 + 자료집 캠퍼스 분리 4개',
        'total': len(rows),
        'counts': {
            'member': sum(1 for r in rows if r['member']),
            'institute': sum(1 for r in rows if r['category'] == '과학기술원'),
            'education': sum(1 for r in rows if r['category'] == '교육대학'),
            'campusExtra': len(CAMPUSES),
        },
        'note': ('2026년 대학정보공시 기준 4년제 일반·교육대학은 192개교(일반 182·교육 10)다. '
                 '대교협 회원대학은 사관학교·경찰대·한국예술종합학교·한국방송통신대학교까지 포함해 197개교이고, '
                 '여기에 대교협 비회원 과학기술원 5개교와 자료집이 따로 다루는 캠퍼스 4개를 더해 206개교를 수록했다. '
                 '로드맵의 198개교는 2013년 교육기본통계 기준 근사치다.'),
    }
    json.dump({'meta': meta, 'universities': rows}, open(OUT, 'w'), ensure_ascii=False, indent=1)
    print('대학 마스터', len(rows), meta['counts'])


if __name__ == '__main__':
    main()
