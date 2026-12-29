"""Built in chapters, one per lesson language, so a judge can try Guruvu with no
PDF and no key.

The samples ship as text in the repo, not as PDFs, because Document AI parsing
needs credits. Each one is a short Class 8 biology chapter: cells,
photosynthesis, respiration and cell division, written the way the textbook
writes it. Telugu, Hindi and English carry the same lesson, so switching the
language switch on the page really changes what the tutor and the quiz speak.
"""
from __future__ import annotations

SAMPLE_SOURCE = "sample-chapter"
SAMPLE_TITLE = "జీవశాస్త్రం: కణం మరియు కిరణజన్య సంయోగక్రియ"
SAMPLE_PAGES = 2

SAMPLE_TEXT = """జీవశాస్త్రం: కణం మరియు కిరణజన్య సంయోగక్రియ

జీవశాస్త్రం అనేది జీవులను అధ్యయనం చేసే శాస్త్రం. మొక్కలు, జంతువులు, సూక్ష్మజీవులు అన్నీ జీవులే. ప్రతి జీవి ఒక కణం లేదా అనేక కణాలతో నిర్మితమై ఉంటుంది.

కణం అనేది జీవుల ప్రాథమిక నిర్మాణ ప్రమాణం. కణ త్వచం కణాన్ని రక్షిస్తుంది. కేంద్రకం కణ నియంత్రణ కేంద్రం. కేంద్రకంలో వంశపారంపర్య లక్షణాలను నిర్ణయించే DNA ఉంటుంది. మైటోకాండ్రియా కణానికి శక్తిని అందిస్తుంది.

కిరణజన్య సంయోగక్రియ అనేది మొక్కలు సూర్యరశ్మి సహాయంతో ఆహారాన్ని తయారు చేసుకునే ప్రక్రియ. ఈ ప్రక్రియ క్లోరోఫిల్ ఉన్న ఆకుపచ్చని భాగాలలో జరుగుతుంది. ఈ ప్రక్రియలో కార్బన్ డయాక్సైడ్ మరియు నీరు ఉపయోగించబడతాయి. ఆక్సిజన్ వాయువు బయటకు విడుదల అవుతుంది. అందుకే మనం పీల్చే గాలిలో ప్రాణవాయువు ఉంటుంది.

శ్వాసక్రియలో గ్లూకోజ్ విచ్ఛిన్నమై శక్తి విడుదల అవుతుంది. ఈ ప్రక్రియ మైటోకాండ్రియాలో జరుగుతుంది. మొక్కలు కూడా రాత్రింబవళ్లు శ్వాసక్రియ చేస్తాయి.

ఆకుపచ్చని మొక్కలు తమ ఆహారాన్ని తామే తయారు చేసుకుంటాయి కాబట్టి వాటిని స్వపోషకాలు అంటారు. మనుషులు మరియు జంతువులు ఆహారం కోసం మొక్కలపై ఆధారపడతాయి కాబట్టి వాటిని పరపోషకాలు అంటారు. ఆహార గొలుసులో మొక్కలు మొదటి స్థానంలో ఉంటాయి.

కణ విభజన ద్వారా ఒక కణం రెండు కణాలుగా మారుతుంది. ఈ విభజన వల్లే మొక్కలు పెరుగుతాయి మరియు గాయాలు మానుతాయి. కణ విభజన సమయంలో కేంద్రకంలోని DNA రెండు భాగాలుగా విడిపోతుంది.
"""


SAMPLE_TEXT_HI = """जीव विज्ञान: कोशिका और प्रकाश संश्लेषण

जीव विज्ञान जीवों का अध्ययन करने वाला विज्ञान है। पौधे, जंतु और सूक्ष्मजीव सभी जीव हैं। हर जीव एक कोशिका या अनेक कोशिकाओं से बना होता है।

कोशिका जीवों की मूल संरचनात्मक इकाई है। कोशिका झिल्ली कोशिका की रक्षा करती है। केंद्रक कोशिका का नियंत्रण केंद्र है। केंद्रक में वह DNA होता है जो वंशानुगत लक्षण तय करता है। माइटोकॉन्ड्रिया कोशिका को ऊर्जा देता है।

प्रकाश संश्लेषण वह प्रक्रिया है जिसमें पौधे सूर्य के प्रकाश की मदद से अपना भोजन बनाते हैं। यह प्रक्रिया क्लोरोफिल वाले हरे भागों में होती है। इस प्रक्रिया में कार्बन डाइऑक्साइड और पानी का उपयोग होता है। ऑक्सीजन गैस बाहर निकलती है। इसीलिए हम जो हवा सांस में लेते हैं उसमें प्राणवायु होती है।

श्वसन में ग्लूकोज टूटता है और ऊर्जा निकलती है। यह प्रक्रिया माइटोकॉन्ड्रिया में होती है। पौधे भी दिन और रात श्वसन करते हैं।

हरे पौधे अपना भोजन खुद बनाते हैं, इसलिए उन्हें स्वपोषी कहते हैं। मनुष्य और जंतु भोजन के लिए पौधों पर निर्भर हैं, इसलिए उन्हें परपोषी कहते हैं। खाद्य श्रृंखला में पौधे पहले स्थान पर होते हैं।

कोशिका विभाजन से एक कोशिका दो कोशिकाओं में बदल जाती है। इसी विभाजन से पौधे बढ़ते हैं और घाव भरते हैं। विभाजन के समय केंद्रक का DNA दो भागों में बंट जाता है।
"""

SAMPLE_TEXT_EN = """Biology: the cell and photosynthesis

Biology is the science that studies living things. Plants, animals and microbes are all living things. Every living thing is made of one cell or many cells.

The cell is the basic structural unit of living things. The cell membrane protects the cell. The nucleus is the control centre of the cell. The nucleus holds the DNA that decides inherited traits. The mitochondria supply energy to the cell.

Photosynthesis is the process by which plants make their own food using sunlight. It happens in the green parts that contain chlorophyll. Carbon dioxide and water are used in this process. Oxygen gas is released. That is why the air we breathe holds oxygen.

In respiration glucose breaks down and energy is released. This happens in the mitochondria. Plants respire day and night as well.

Green plants make their own food, so they are called autotrophs. Humans and animals depend on plants for food, so they are called heterotrophs. Plants stand first in a food chain.

Cell division turns one cell into two cells. That division is how plants grow and how wounds heal. During division the DNA in the nucleus splits into two parts.
"""

SAMPLES = {
    "te-IN": {"title": SAMPLE_TITLE, "text": SAMPLE_TEXT},
    "hi-IN": {"title": "जीव विज्ञान: कोशिका और प्रकाश संश्लेषण", "text": SAMPLE_TEXT_HI},
    "en-IN": {"title": "Biology: the cell and photosynthesis", "text": SAMPLE_TEXT_EN},
}


def sample_for(language: str) -> dict:
    """The sample chapter for a lesson language, Telugu when it is unknown."""
    return SAMPLES.get(language, SAMPLES["te-IN"])


def sample_source(language: str) -> str:
    """One stored chapter per language, so each loads once."""
    return f"{SAMPLE_SOURCE}:{language}"
