import json
import logging
from django.conf import settings

logger = logging.getLogger(__name__)

CATEGORY_MAP = {
    'bug': 'bug',
    'billing': 'billing',
    'technical': 'technical',
    'tech': 'technical',
    'general': 'general',
    'support': 'general',
    'feature': 'general',
    'question': 'general',
    'issue': 'bug',
    'problem': 'bug',
}

PRIORITY_MAP = {
    'low': 'low',
    'minor': 'low',
    'medium': 'medium',
    'normal': 'medium',
    'high': 'high',
    'critical': 'high',
    'urgent': 'urgent',
    'emergency': 'urgent',
}


def analyze_ticket(subject, description):
    provider = getattr(settings, 'AI_PROVIDER', 'openai')
    if provider == 'gemini':
        return _analyze_with_gemini(subject, description)
    return _analyze_with_openai(subject, description)


def _analyze_with_openai(subject, description):
    try:
        import openai
        openai.api_key = settings.OPENAI_API_KEY
        prompt = _build_prompt(subject, description)
        response = openai.ChatCompletion.create(
            model='gpt-3.5-turbo',
            messages=[{'role': 'user', 'content': prompt}],
            temperature=0.3,
            max_tokens=500,
        )
        content = response.choices[0].message.content
        return _parse_ai_response(content)
    except ImportError:
        logger.warning('openai package not installed, using fallback analysis')
        return _fallback_analysis(subject, description)
    except Exception as e:
        logger.error(f'OpenAI API call failed: {e}')
        raise


def _analyze_with_gemini(subject, description):
    try:
        import google.generativeai as genai
        genai.configure(api_key=settings.GEMINI_API_KEY)
        model = genai.GenerativeModel('gemini-pro')
        prompt = _build_prompt(subject, description)
        response = model.generate_content(prompt)
        return _parse_ai_response(response.text)
    except ImportError:
        logger.warning('google-generativeai package not installed, using fallback analysis')
        return _fallback_analysis(subject, description)
    except Exception as e:
        logger.error(f'Gemini API call failed: {e}')
        raise


def _build_prompt(subject, description):
    return (
        f'You are a support ticket classifier. Analyze the following ticket and respond with '
        f'valid JSON only (no markdown, no code fences).\n\n'
        f'Subject: {subject}\n'
        f'Description: {description}\n\n'
        f'Respond with a JSON object containing:\n'
        f'- "category": one of ["bug", "billing", "technical", "general"]\n'
        f'- "priority": one of ["low", "medium", "high", "urgent"]\n'
        f'- "reply_text": a professional suggested reply (max 2000 chars)'
    )


def _parse_ai_response(content):
    content = content.strip()
    if content.startswith('```'):
        content = content.split('\n', 1)[1]
        content = content.rsplit('```', 1)[0]
    content = content.strip()

    data = json.loads(content)

    category = CATEGORY_MAP.get(data.get('category', '').lower(), 'general')
    priority = PRIORITY_MAP.get(data.get('priority', '').lower(), 'medium')
    reply_text = data.get('reply_text', '')[:2000]

    return {
        'category': category,
        'priority': priority,
        'reply_text': reply_text,
    }


def _fallback_analysis(subject, description):
    subject_lower = subject.lower() + ' ' + description.lower()

    if any(w in subject_lower for w in ['bill', 'payment', 'charge', 'invoice', 'refund']):
        category = 'billing'
    elif any(w in subject_lower for w in ['login', 'password', 'install', 'setup', 'config', 'network']):
        category = 'technical'
    elif any(w in subject_lower for w in ['bug', 'error', 'crash', 'broken', 'fail']):
        category = 'bug'
    else:
        category = 'general'

    if any(w in subject_lower for w in ['urgent', 'emergency', 'critical', 'asap', 'immediately']):
        priority = 'urgent'
    elif any(w in subject_lower for w in ['high', 'important', 'blocker', 'cannot', 'cant work']):
        priority = 'high'
    elif any(w in subject_lower for w in ['low', 'minor', 'trivial', 'suggestion', 'nice to have']):
        priority = 'low'
    else:
        priority = 'medium'

    reply_text = (
        f'Thank you for your ticket regarding "{subject}". '
        f'Our team has categorized this as a {category} issue with {priority} priority. '
        f'We will review it and get back to you shortly. '
        f'If you have any additional information to share, please reply to this message.'
    )[:2000]

    return {
        'category': category,
        'priority': priority,
        'reply_text': reply_text,
    }
