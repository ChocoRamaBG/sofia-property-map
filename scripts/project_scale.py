"""How big a described project is: nothing, a whole building, or a large one.

Registers state no size, so this reads the project's own description. The first
named thing is the subject: "Кабел до жилищна сграда" is a cable, while
"Жилищна сграда с кабел" is a building. Patterns avoid Python-only syntax so the
same rules can be measured elsewhere.
"""

from __future__ import annotations

import re

WHOLE, LARGE = 32, 64

# Openings that say nothing about the subject.
LEAD = (r"^(?:[^а-яa-z0-9]+|(?:обект|строеж|подобект|проект|за|на|и|нов[аи]?|ново|един|една|едно|два|две|три|броя?|бр|строителство|ново строителство|застрояване|изграждане|изгр|построяване|етапно|устойчиво|група от|"
        r"заповед|разрешение|издаване|инвестиционен|инвестиционно|намерение|проектиране|узаконяване|"
        r"(?:първи|втори|трети|i|ii|iii|\d+-?(?:ви|ри|ти)?) етап|етап \d*|изпълнение|цялостн[оа]|първ[аи]|втор[аи]|фаза)(?![а-я]))+")

BUILDING = (r"(?:сград(?!н)|къща|къщи|къщичк|вила(?![а-я])|вили(?![а-я])|хотел|мотел|хостел|хале|халета|цех|склад|салон|корпус|логистич|завод|фабрик|предприят|училищ|детска градин|детски градин|детска ясл|ясла|болниц|"
            r"поликлиник|медицински център|търговски център|търговски комплекс|бизнес центъ?р|супермаркет|хипермаркет|магазин|автосервиз|автомивк|бензиностанц|газостанц|общежити|кампус|църква|храм|параклис|"
            r"спортна зала|спортен комплекс|спортен център|жилищен комплекс|жилищн[аи] груп|комплекс|к-с |жк |жил\.|блок |дом(?![а-я])|клуб(?![а-я])|ферма|птицеферм|хоспис|автокъща|шоурум|офис|административ|производствен|"
            r"многофункционал|културен център|театър|музей|библиотек|читалищ|гара |автогара|терминал|паркинг-гараж|многоетажен паркинг|ресторант|заведение|апартхотел|център|база|лаборатор)")

# Subjects that are never a building.
MINOR = (r"(?:кабел|кабл|ел[\. ]|ел\.|електр|енергийн[аи] (?:захр|връз)|оптич|външно|външн[аи]|вътрешн|трафо|бктп|ктп|мтт|тп |мктп|вл |въздушн|подстанц|фотоволт|фотовал|фец|фвец|фви|соларн|слънчев|инсталац|съоръж|"
         r"водопров|водоснаб|канализ|вик |ввик|свк|свив|скво|сво|ско|уличн|улиц|път|пътн|транспортн|кръстовищ|тротоар|газо|газиф|топло|отклонен|присъедин|захранв|захранение|"
         r"приемо|приемн[ао]-|базов|телекомуник|антен|мачт|покривн[аи] мачт|плътн|огра|подпорн|монтаж|демонтаж|подмян|премахв|разрушав|събаряне|преместв|преместваем|остък|усвояван|затварян|навес|пергол|козирк|"
         r"басейн|открит басейн|водна площ|водн|сондаж|сондаж|тръбен кладен|кладенец|изгребн|асансьор|външен асан|платформ|рампа|стълб|парапет|балкон|тераса|тавански|тавана|покрив|хидроизол|"
         r"преустр|приспособ|промяна|смяна|обединяв|разделян|отделян|обособяв|адаптац|детска площадк|детски площадк|площадк|спортн[аи] площадк|фитнес на откр|игрищ|футболн|"
         r"допълващ|лятн|барбекю|беседк|гараж|паркинг|паркомест|парк |парков|озелен|благоустр|вертикалн|реклам|билборд|павилион|складово помещ|помещен|самостоят|апартамент(?!е?н)|ап\.|ателие|мазе|"
         r"зарядн|станци|помпен|резервоар|силоз|изкоп|укреп|геозащ|дренаж|дъждов|мост|паметник|чешм|фонтан|подлез|депо|сметище|трасе|жп|релсов|метро|"
         r"спомаг|тоалетн|портал|пропускв|климат|вентил|отопл|котел|горелк|хладилн|мобилн|временн|контейн|достъпна среда|подход)")

EXTENSION = r"(?:надстр|пристр|дострояв|достройк|разширение на (?:[а-я]+ )?(?:сград|предприят|хотел|производ|склад|училищ|база|цех))"
RENEWAL = r"(?:конструктивно укрепване|реализация на|внедряване|изпълнение на мерки|програма|национална програма|основен ремонт|осн\. ремонт|осъвременяв|реконструкц|модерниз|рехабилит|обновяв|саниран|енергийн[а-я]* ефективн|енергоефектив|енергоспест|енергийн[а-я]* обнов|мерки за (?:ее|енерг)|реставрац|консервац|цялостен ремонт|въвеждане на мерки|текущ и основен|ремонт)"
# A renewal of only a part, or of something that is no building.
PART = (r"(?:апартамент|ап\.|самостоят|(?<![а-я])сос|тавански|покрив|етаж(?!н)|ет\.|помещен|магазин|офис|кабинет|ателие|заведение|кафе|аптек|балкон|тераса|санитарн|тоалетн|стая|стаи|стълбищ|фасад[аи] на|вход(?!ове)|кухн|фоай|котелн|абонатн|"
        r"инсталац|кабел|мрежа|електропров|водопров|канализ|улиц|път|тротоар|площадк|игрищ|терен|двор|парк|мост|трафопост|уредба|подстанц|съоръж|оград|асансьор|платформ|станци|гараж|зала|басейн)")
SMALL = r"(?:едн[оа]фам|двуфам|едноетажн|вил(?:а|и|на|ни|ен)(?![а-я])|къща|къщи|къщичк|инвентар|(?<![а-я])стопанск[аи] (?:сград|постройк)|бунгал|постройк)"
BIG = r"(?:многофам|комплекс|(?<!семеен )хотел|завод|блок(?![а-я])|(?:група от|три|четири|пет|шест|седем|осем|девет|десет|(?<![\d.,])(?:[3-9]|\d\d)) (?:броя |бр\.? )?(?:двуетажни |едноетажни |нови )*(?:едн[оа]фам|двуфам|вилни|къщи))"

# An extension of one home or a small attachment, not of the building.
ATTACHED = r"(?:тераса|балкон|апартамент(?!е?н)|самостоят|навес|асансьор|рампа|козирк|остъкл|платформ|магазин|заведение|кафе|гараж|стълбищ|тоалетн|склад|перг)"
# A permit that amends or renews an earlier one names the project afterwards.
AMENDS = (r"^(?:за )?(?:преработка|допълва|допълвам|презаверка|презаверяване|допълване|допълнение|изменение|промяна по време|промени по време|преиздаване)(?![а-я])"
          r".{0,110}?(?=(?:многофам|едн[оа]фам|двуфам|жилищн|смесен|сград|хотел|комплекс|производств|складов|търговск|административн|офис сград))")
CONVERSION = (r"^(?:вътрешно |частично |основно |цялостно )?(?:преустр|промяна|смяна|приспособ)[^:]{0,55}?(?<![а-я])на (?:същ[а-я]*\.? |цялата |цяла |част от )?"
              r"(?:[а-я-]+(?:на|ен|ска|ски|ни|ови) ){0,2}(?:сграда|сгради|хотел|хале|цех|къща|училище|болница|база|комплекс|фабрика)(?![а-я])")

# A shop or office named first can still be one unit inside a standing building:
# "Магазин - пр-во на гараж", "Салон в бл. 51", a five-part unit identifier.
REBUILT = (r"(?:вътр[а-я.]* ?|временно )*(?:пр-во|пр - во|преустр[а-я]*|преутс[а-я]*) на (?:част|същ|гараж|магазин|общ[оаи]|офис|кафе|помещ|со |сос |самост|обект|аптек|жилищ|бар |парт|санит|студ|салон|избен|банк|апарт|лаборатор|зала|стая|склад|бивш|сграда)")
INTERIOR = r"(?:" + REBUILT + r"|(?<![а-я])в (?:бл\.?|блок) ?№? ?[0-9]+)"
UNIT = r"(?<![0-9.])[0-9]{5}(?:\.[0-9]{1,6}){4}(?![0-9])"
STANDALONE = r"(?:[а-я.-]+ ){0,3}(?:сград|жил\.|хотел|комплекс|блок|къщ|вил|корпус|база)"

# Subjects that contain a building word but only serve another building.
AUXILIARY = r"(?:сград[аи] на допълващо|допълващо|.{0,40}преустройство на (?:помещени|част))"
RELATION = r"(?<![а-я])(?:към|до|от|в|във|върху|при|за|на|около|между)(?![а-я])"
LOOKALIKES = str.maketrans("aeopcxy", "аеорсху")

COMPILED = {name: re.compile(value) for name, value in dict(LEAD=LEAD, BUILDING=BUILDING, MINOR=MINOR, EXTENSION=EXTENSION, RENEWAL=RENEWAL, PART=PART, SMALL=SMALL, BIG=BIG,
                                                                   ATTACHED=ATTACHED, AMENDS=AMENDS, CONVERSION=CONVERSION, AUXILIARY=AUXILIARY, INTERIOR=INTERIOR, UNIT=UNIT, STANDALONE=STANDALONE,
                                                                   MINOR_BEFORE_EXTENSION=MINOR.replace("преустр|", "").replace("вътрешн|", ""), RELATION=RELATION).items()}


def plain(text: str) -> str:
    # Typists mix Latin letters into Bulgarian words: "ЕНЕРГИЙНO", "eл.".
    text = re.sub(r"(?<=[а-я])[aeopcxy]+|[aeopcxy]+(?=[а-я])", lambda match: match[0].translate(LOOKALIKES), text.casefold())
    return re.sub(r"\s+", " ", re.sub(r"[\"'„“”«»‘’`‚,/\\()]+", " ", text.replace("ѝ", "и"))).strip()


def project_scale(description: str) -> int:
    """Return the scale bits of one stated project description."""
    text = plain(description)
    subject = COMPILED["LEAD"].sub("", COMPILED["AMENDS"].sub("", COMPILED["LEAD"].sub("", text))).strip()
    if not subject or COMPILED["AUXILIARY"].match(subject):
        return 0
    standalone = COMPILED["STANDALONE"].match(subject)
    if COMPILED["UNIT"].search(subject[:220]) and not standalone and not COMPILED["RENEWAL"].match(subject):
        return 0
    extension = COMPILED["EXTENSION"].search(subject[:160])
    renewal = COMPILED["RENEWAL"].match(subject)
    conversion = COMPILED["CONVERSION"].match(subject)
    whole = False
    if extension and COMPILED["ATTACHED"].search(subject[extension.end():extension.end() + 34]):
        whole = False
    elif conversion and "част от" not in conversion[0] and not COMPILED["PART"].search(conversion[0] + subject[conversion.end():conversion.end() + 14]) and "кота" not in subject[:200]:
        whole = True
    elif extension and not COMPILED["MINOR_BEFORE_EXTENSION"].match(subject):
        whole = True
    elif renewal:
        rest = subject[renewal.end():renewal.end() + 170]
        building, part = COMPILED["BUILDING"].search(rest), COMPILED["PART"].search(rest)
        whole = bool(building) and (part is None or building.start() < part.start())
    elif not COMPILED["MINOR"].match(subject) and (standalone or not COMPILED["INTERIOR"].search(subject[:220])):
        # The building has to be the subject itself, not what something is "към".
        head = COMPILED["RELATION"].split(subject, maxsplit=1)[0]
        whole = COMPILED["BUILDING"].search(head[:120]) is not None
    if not whole:
        return 0
    small = COMPILED["SMALL"].search(subject[:110])
    return WHOLE | (LARGE if COMPILED["BIG"].search(text[:260]) or not small else 0)
