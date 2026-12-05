"""Made-up sample conversations used to test the playbook (and later as demo data).

The seller is a Shenzhen LED lighting maker. Every name and company here is fictional.
"""

JAPAN_HESITANT = {
    "channel": "call",
    "contact": "Kenji Tanaka",
    "company": "Osaka Lumina Trading",
    "country": "Japan",
    "outcome": "No decision. Asked for specs in Japanese and said he must discuss with his team.",
    "text": """AI: Hello Mr. Tanaka, this is Bridge, an AI assistant calling for Shenzhen Brightway Lighting. Is now a good time?
Tanaka: Ah, yes... a few minutes is fine.
AI: Great. We make commercial LED panels with a 5-year warranty. I'd love to send a quote today and get your order started this month. Can we agree on 2,000 units?
Tanaka: Hmm. That is... a little fast. The price looks reasonable. But I cannot decide alone. My team and our purchasing manager must review together.
AI: Of course. Is there any way to confirm something today?
Tanaka: It is difficult. Also, our engineers prefer to read specifications in Japanese. Do you have documents in Japanese?
AI: We have English documents right now.
Tanaka: I see. Please send them, and we will consider. Maybe next month we can talk with my team.
AI: Thank you, Mr. Tanaka. I'll send the specs today.
Tanaka: Thank you. Goodbye.""",
}

SPAIN_WARM = {
    "channel": "call",
    "contact": "María López",
    "company": "Lumen Ibérica Distribuciones",
    "country": "Spain",
    "outcome": "Booked a video demo for Thursday 5pm Madrid time; wants samples.",
    "text": """AI: Hola María, I'm Bridge, an AI assistant calling for Shenzhen Brightway Lighting. Is this a good moment?
María: Yes, yes! You caught me after lunch, perfect timing. Earlier today was crazy, I had meetings all morning.
AI: Glad it works now. How was the weekend? I saw Real Madrid had a big match.
María: Ah, don't even start! What a game. Okay, okay, tell me about your lights.
AI: We make LED panels and warehouse high-bay lights with a 5-year warranty, and we can ship to Valencia in about 30 days.
María: Interesting. My clients are mostly small hotels and shops. Design matters a lot to them, not only price.
AI: We have a slim design range that hotels like. Would a short video demo help, with samples sent after?
María: Yes, I like that. Can we do Thursday, around five in the afternoon? Mornings are impossible for me.
AI: Thursday at 5pm Madrid time is booked. I'll send an invite and arrange samples.
María: Perfect. Un abrazo!""",
}

UAE_FORMAL = {
    "channel": "call",
    "contact": "Khalid Al Mansoori",
    "company": "Al Noor Building Supplies",
    "country": "United Arab Emirates",
    "outcome": "Interested; asked for company profile and trade licence; follow-up meeting after the weekend.",
    "text": """AI: Good afternoon, Mr. Al Mansoori. This is Bridge, an AI assistant calling on behalf of Shenzhen Brightway Lighting. Thank you for agreeing to speak with us.
Khalid: Good afternoon. You are welcome. Before we discuss prices, tell me about your company. How long have you been in business? Who are your partners here in the Gulf?
AI: We were founded in 2009, we have 300 employees, and we supply contractors in Saudi Arabia and Qatar.
Khalid: Good. In our business, trust comes first. We work with suppliers for many years, not one order.
AI: That's how we like to work too. Would it help if I sent our company profile and certificates?
Khalid: Yes, please send the company profile and your trade licence. Also ISO certificates. My brother handles the projects, he will also review.
AI: I'll send them today. When would be good to meet again?
Khalid: Not this Friday. Next week, Monday or Tuesday, after the weekend.
AI: Understood. I'll suggest Monday or Tuesday next week.
Khalid: Thank you. Peace be upon you.""",
}

SAMPLES = {"japan": JAPAN_HESITANT, "spain": SPAIN_WARM, "uae": UAE_FORMAL}
