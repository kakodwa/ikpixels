document.addEventListener('DOMContentLoaded', () => {
  // Helper to read Django CSRF cookie
  function getCookie(name) {
    let cookieValue = null;
    if (document.cookie && document.cookie !== '') {
      const cookies = document.cookie.split(';');
      for (let i = 0; i < cookies.length; i++) {
        const cookie = cookies[i].trim();
        if (cookie.substring(0, name.length + 1) === (name + '=')) {
          cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
          break;
        }
      }
    }
    return cookieValue;
  }

  // Mobile Navigation Toggle
  const toggleBtn = document.getElementById('mobileToggle');
  const navMenu = document.getElementById('navMenu');

  if (toggleBtn && navMenu) {
    toggleBtn.addEventListener('click', () => {
      navMenu.classList.toggle('open');
      const isOpen = navMenu.classList.contains('open');
      toggleBtn.setAttribute('aria-expanded', isOpen);
    });
  }

  // Portfolio Category Filter (supports single or space-separated categories)
  const filterBtns = document.querySelectorAll('[data-filter]');
  const projectCards = document.querySelectorAll('[data-category]');

  if (filterBtns.length && projectCards.length) {
    filterBtns.forEach(btn => {
      btn.addEventListener('click', () => {
        filterBtns.forEach(b => b.classList.remove('btn-navy'));
        filterBtns.forEach(b => b.classList.add('btn-outline-navy'));
        btn.classList.remove('btn-outline-navy');
        btn.classList.add('btn-navy');

        const filter = btn.getAttribute('data-filter');
        projectCards.forEach(card => {
          const categories = (card.getAttribute('data-category') || '').split(/\s+/);
          if (filter === 'all' || categories.includes(filter)) {
            card.style.display = 'flex';
          } else {
            card.style.display = 'none';
          }
        });
      });
    });
  }

  // Dynamic Project Enquiry Form Handler (POSTs to Django backend /api/enquiries/)
  const enquiryForm = document.getElementById('enquiryForm');
  const formAlert = document.getElementById('formAlert');

  if (enquiryForm && formAlert) {
    enquiryForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      const submitBtn = enquiryForm.querySelector('button[type="submit"]');
      const originalBtnText = submitBtn.textContent;
      submitBtn.disabled = true;
      submitBtn.textContent = 'Submitting...';

      const subjectInput = document.getElementById('id_subject');
      const subjectVal = subjectInput ? subjectInput.value.trim() : '';
      const rawDetails = document.getElementById('projectDetails').value.trim();
      const combinedDetails = subjectVal
        ? `Subject: ${subjectVal}\n\n${rawDetails}`
        : rawDetails;

      const payload = {
        full_name: document.getElementById('fullName').value.trim(),
        organization: document.getElementById('organization').value.trim(),
        email: document.getElementById('email').value.trim(),
        phone: document.getElementById('phone').value.trim(),
        service_type: document.getElementById('serviceType').value,
        project_details: combinedDetails
      };

      try {
        const csrftoken = getCookie('csrftoken');
        const res = await fetch('/api/enquiries/', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': csrftoken || ''
          },
          body: JSON.stringify(payload)
        });
        const data = await res.json();

        if (res.ok && data.success) {
          formAlert.style.backgroundColor = '#FFF4ED';
          formAlert.style.borderColor = '#F26606';
          formAlert.style.color = '#9A3412';
          formAlert.innerHTML = `<strong>Enquiry Saved (Ref #${data.enquiry_id}):</strong> ${data.message}`;
          formAlert.style.display = 'block';
          enquiryForm.reset();
        } else {
          throw new Error(data.error || 'Could not submit enquiry.');
        }
      } catch (err) {
        formAlert.style.backgroundColor = '#FEF2F2';
        formAlert.style.borderColor = '#EF4444';
        formAlert.style.color = '#991B1B';
        formAlert.innerHTML = `<strong>Notice:</strong> ${err.message} You can also reach us instantly via WhatsApp (+265 882 935 706).`;
        formAlert.style.display = 'block';
      } finally {
        submitBtn.disabled = false;
        submitBtn.textContent = originalBtnText;
      }
    });
  }
});