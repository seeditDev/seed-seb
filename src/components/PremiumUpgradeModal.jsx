import React, { useState, useEffect } from 'react';
import { FaStar, FaCheck, FaTimes, FaShieldAlt, FaSyncAlt, FaLock } from 'react-icons/fa';
import { SUBSCRIPTION_PLANS, getSubscriptionPlans } from '../services/razorpayService';
import { db } from '../lib/firebase-config';
import { doc, getDoc, collection, query, where, getDocs, updateDoc, serverTimestamp } from 'firebase/firestore';
import { checkSubscriptionStatus } from '../services/subscriptionValidator';

export function SubscriptionVerificationContainer({
  isOpen = true,
  onClose,
  user,
  onUpgradeSuccess,
  title = 'SEED Premium Membership & Verification',
  subtitle = 'Purchases and subscriptions are managed on the web portal. Verify your status below.',
}) {
  const [plans, setPlans] = useState(SUBSCRIPTION_PLANS);
  const [selectedPlanId, setSelectedPlanId] = useState('premium_annual');
  const [verifying, setVerifying] = useState(false);
  const [statusMsg, setStatusMsg] = useState(null);

  useEffect(() => {
    let isMounted = true;
    getSubscriptionPlans().then((loadedPlans) => {
      if (isMounted && loadedPlans && loadedPlans.length) {
        setPlans(loadedPlans);
      }
    }).catch(() => {});
    return () => { isMounted = false; };
  }, []);

  if (!isOpen) return null;

  const selectedPlan = plans.find(p => p.id === selectedPlanId) || plans[0];

  const handleVerifyStatus = async () => {
    if (!user?.uid) {
      setStatusMsg({ type: 'error', text: 'You must be signed in to verify your subscription.' });
      return;
    }

    setVerifying(true);
    setStatusMsg(null);

    try {
      const userRef = doc(db, 'users', user.uid);
      const snap = await getDoc(userRef);

      if (!snap.exists()) {
        setStatusMsg({ type: 'error', text: 'User profile not found in database.' });
        return;
      }

      const userData = snap.data();

      // 1. Query payments collection to verify genuine Razorpay transaction
      const paymentsRef = collection(db, 'payments');
      const paymentsQuery = query(
        paymentsRef,
        where('userId', '==', user.uid),
        where('status', '==', 'success')
      );
      const paymentsSnap = await getDocs(paymentsQuery);

      let activePayment = null;
      paymentsSnap.docs.forEach((docSnap) => {
        const pData = docSnap.data();
        const endMs = pData.premiumEndDate ? new Date(pData.premiumEndDate).getTime() : NaN;
        if (!isNaN(endMs) && endMs > Date.now()) {
          if (!activePayment || endMs > new Date(activePayment.premiumEndDate).getTime()) {
            activePayment = { id: docSnap.id, ...pData };
          }
        }
      });

      // 2. Check for active campus institution license
      const isInstitutionPro = Boolean(userData.cohortIsPremium || userData.institutionIsPremium || userData.tenantIsPremium);
      const institutionEndDateStr = userData.cohortPremiumEndDate || userData.tenantPremiumEndDate;
      const instEndMs = institutionEndDateStr ? new Date(institutionEndDateStr).getTime() : NaN;
      const hasActiveInstitution = isInstitutionPro && (!isNaN(instEndMs) ? Date.now() <= instEndMs : true);

      if (activePayment) {
        const expiryDate = new Date(activePayment.premiumEndDate).toLocaleDateString(undefined, {
          year: 'numeric',
          month: 'short',
          day: 'numeric',
        });
        setStatusMsg({
          type: 'success',
          text: `Verified! Active SEED Premium (${activePayment.planName || 'Annual Pro'}) confirmed until ${expiryDate}.`,
        });

        // Update user document in Firestore to persist verified status
        await updateDoc(userRef, {
          isPremium: true,
          premium: true,
          subscriptionStatus: 'active',
          premiumPlan: activePayment.planId || 'premium_annual',
          premiumStartDate: activePayment.premiumStartDate || new Date().toISOString(),
          premiumEndDate: activePayment.premiumEndDate,
          lastPaymentId: activePayment.paymentId || activePayment.id,
          updatedAt: serverTimestamp(),
        });

        // Update local session
        try {
          const cached = JSON.parse(localStorage.getItem('auth_data') || '{}');
          if (cached) {
            cached.isPremium = true;
            cached.premium = true;
            cached.subscriptionStatus = 'active';
            cached.premiumPlan = activePayment.planId || 'premium_annual';
            cached.premiumStartDate = activePayment.premiumStartDate;
            cached.premiumEndDate = activePayment.premiumEndDate;
            cached.lastPaymentId = activePayment.paymentId || activePayment.id;
            localStorage.setItem('auth_data', JSON.stringify(cached));
          }
        } catch { /* ignore storage error */ }

        window.dispatchEvent(new Event('seedit:premium-updated'));

        if (onUpgradeSuccess) {
          onUpgradeSuccess({
            success: true,
            isPremium: true,
            plan: activePayment.planId || 'premium_annual',
            endDate: activePayment.premiumEndDate,
          });
        }

        if (typeof onClose === 'function') {
          setTimeout(() => onClose(), 2000);
        }
      } else if (hasActiveInstitution) {
        const instExpiry = !isNaN(instEndMs)
          ? new Date(instEndMs).toLocaleDateString(undefined, { year: 'numeric', month: 'short', day: 'numeric' })
          : 'Campus Session';
        setStatusMsg({
          type: 'success',
          text: `Verified! Campus Pro License confirmed active (${instExpiry}).`,
        });
        window.dispatchEvent(new Event('seedit:premium-updated'));
        if (onUpgradeSuccess) {
          onUpgradeSuccess({
            success: true,
            isPremium: true,
            plan: 'institution_pro',
            endDate: institutionEndDateStr || null,
          });
        }
        if (typeof onClose === 'function') {
          setTimeout(() => onClose(), 2000);
        }
      } else {
        // No valid payment and no campus license: clean up any stale flags
        if (userData.isPremium || userData.subscriptionStatus === 'active') {
          await updateDoc(userRef, {
            isPremium: false,
            premium: false,
            subscriptionStatus: 'none',
            updatedAt: serverTimestamp(),
          }).catch(() => {});

          try {
            const cached = JSON.parse(localStorage.getItem('auth_data') || '{}');
            if (cached) {
              cached.isPremium = false;
              cached.premium = false;
              cached.subscriptionStatus = 'none';
              localStorage.setItem('auth_data', JSON.stringify(cached));
            }
          } catch { /* ignore storage error */ }
        }

        setStatusMsg({
          type: 'error',
          text: 'No active subscription or completed payment found. Please purchase SEED Premium on seedit.site first.',
        });
      }
    } catch (err) {
      console.error('[SubscriptionVerificationContainer] Verification error:', err);
      setStatusMsg({
        type: 'error',
        text: 'Network error verifying status: ' + (err?.message || 'Please check your connection.'),
      });
    } finally {
      setVerifying(false);
    }
  };

  const currentSub = checkSubscriptionStatus(user);

  return (
    <section
      aria-label="Subscription Verification & Plans"
      style={{
        width: '100%',
        background: 'linear-gradient(180deg, rgba(17, 24, 39, 0.96) 0%, rgba(11, 17, 32, 0.98) 100%)',
        border: '1px solid rgba(245, 158, 11, 0.35)',
        borderRadius: '18px',
        boxShadow: '0 12px 36px rgba(0, 0, 0, 0.35), 0 0 28px rgba(245, 158, 11, 0.08)',
        color: '#f3f4f6',
        padding: '24px',
        position: 'relative',
        overflow: 'hidden',
        boxSizing: 'border-box',
        textAlign: 'left',
      }}
    >
      {/* Ambient Top Glow */}
      <div
        style={{
          position: 'absolute',
          top: '-60px',
          left: '50%',
          transform: 'translateX(-50%)',
          width: '320px',
          height: '110px',
          background: 'radial-gradient(circle, rgba(245, 158, 11, 0.25) 0%, transparent 70%)',
          pointerEvents: 'none',
        }}
      />

      {/* Header Row */}
      <div
        style={{
          display: 'flex',
          alignItems: 'flex-start',
          justifyContent: 'space-between',
          gap: '16px',
          marginBottom: '18px',
          flexWrap: 'wrap',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '14px' }}>
          <div
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              justifyContent: 'center',
              width: '46px',
              height: '46px',
              borderRadius: '14px',
              background: 'linear-gradient(135deg, #f59e0b, #d97706)',
              boxShadow: '0 6px 18px rgba(245, 158, 11, 0.3)',
              flexShrink: 0,
            }}
          >
            <FaStar size={22} color="#ffffff" />
          </div>
          <div>
            <h3 style={{ fontSize: '19px', fontWeight: '800', margin: '0 0 4px 0', letterSpacing: '-0.01em', color: '#ffffff' }}>
              {title}
            </h3>
            <p style={{ fontSize: '13px', color: '#9ca3af', margin: 0, lineHeight: '1.4' }}>
              {subtitle}
            </p>
          </div>
        </div>

        {typeof onClose === 'function' && (
          <button
            type="button"
            onClick={onClose}
            aria-label="Hide subscription container"
            title="Dismiss"
            style={{
              background: 'rgba(255, 255, 255, 0.06)',
              border: '1px solid rgba(255, 255, 255, 0.12)',
              borderRadius: '8px',
              width: '32px',
              height: '32px',
              display: 'inline-flex',
              alignItems: 'center',
              justifyContent: 'center',
              color: '#9ca3af',
              cursor: 'pointer',
              flexShrink: 0,
              transition: 'all 0.15s',
            }}
            onMouseEnter={(e) => { e.currentTarget.style.color = '#fff'; e.currentTarget.style.background = 'rgba(255,255,255,0.14)'; }}
            onMouseLeave={(e) => { e.currentTarget.style.color = '#9ca3af'; e.currentTarget.style.background = 'rgba(255,255,255,0.06)'; }}
          >
            <FaTimes size={13} />
          </button>
        )}
      </div>

      {/* Active Premium Card if user is already Pro */}
      {currentSub.isPremium && currentSub.status === 'active' && (
        <div
          style={{
            background: 'linear-gradient(135deg, rgba(16, 185, 129, 0.15) 0%, rgba(5, 150, 105, 0.1) 100%)',
            border: '1px solid rgba(16, 185, 129, 0.4)',
            borderRadius: '12px',
            padding: '12px 16px',
            marginBottom: '16px',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            gap: '12px',
            flexWrap: 'wrap',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
            <FaStar style={{ color: '#10b981', fontSize: '18px', flexShrink: 0 }} />
            <div>
              <div style={{ fontSize: '13px', fontWeight: '700', color: '#34d399' }}>
                Active {currentSub.plan === 'premium_annual' ? 'Annual Pro' : 'Monthly'} Membership
              </div>
              <div style={{ fontSize: '11.5px', color: '#94a3b8' }}>
                Expires on {currentSub.endDate ? new Date(currentSub.endDate).toLocaleDateString(undefined, { year: 'numeric', month: 'short', day: 'numeric' }) : 'N/A'}
                {typeof currentSub.daysLeft === 'number' ? ` (${currentSub.daysLeft} days remaining)` : ''}
              </div>
            </div>
          </div>
          <span style={{ fontSize: '11px', fontWeight: '800', background: 'rgba(16, 185, 129, 0.25)', color: '#34d399', padding: '3px 8px', borderRadius: '10px' }}>
            ACTIVE
          </span>
        </div>
      )}

      {/* Plan Cards Selection + Benefits Grid */}
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))',
          gap: '14px',
          marginBottom: '16px',
        }}
      >
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(170px, 1fr))', gap: '12px' }}>
          {plans.map((plan) => {
            const isSelected = plan.id === selectedPlanId;
            return (
              <div
                key={plan.id}
                onClick={() => setSelectedPlanId(plan.id)}
                style={{
                  position: 'relative',
                  padding: '15px',
                  borderRadius: '14px',
                  border: isSelected ? '2px solid #f59e0b' : '1px solid rgba(255, 255, 255, 0.1)',
                  background: isSelected ? 'rgba(245, 158, 11, 0.08)' : 'rgba(255, 255, 255, 0.03)',
                  cursor: 'pointer',
                  transition: 'all 0.15s ease',
                  textAlign: 'left',
                }}
              >
                {plan.popular && (
                  <span
                    style={{
                      position: 'absolute',
                      top: '-9px',
                      right: '12px',
                      background: 'linear-gradient(135deg, #f59e0b, #d97706)',
                      color: '#000',
                      fontSize: '10px',
                      fontWeight: '800',
                      padding: '2px 8px',
                      borderRadius: '10px',
                      textTransform: 'uppercase',
                    }}
                  >
                    BEST VALUE
                  </span>
                )}
                <div style={{ fontSize: '12px', fontWeight: '600', color: isSelected ? '#fbbf24' : '#9ca3af', marginBottom: '4px' }}>
                  {plan.name}
                </div>
                <div style={{ display: 'flex', alignItems: 'baseline', gap: '6px', marginBottom: '4px' }}>
                  <span style={{ fontSize: '22px', fontWeight: '800', color: '#ffffff' }}>₹{plan.priceINR}</span>
                  <span style={{ fontSize: '12.5px', color: '#6b7280', textDecoration: 'line-through' }}>₹{plan.originalPriceINR}</span>
                </div>
                <div style={{ fontSize: '11px', color: '#10b981', fontWeight: '700' }}>
                  {plan.savingsPct} · {plan.duration}
                </div>
              </div>
            );
          })}
        </div>

        {/* Benefits Checklist */}
        <div
          style={{
            background: 'rgba(255, 255, 255, 0.02)',
            border: '1px solid rgba(255, 255, 255, 0.08)',
            borderRadius: '14px',
            padding: '14px 16px',
          }}
        >
          <div style={{ fontSize: '11px', fontWeight: '700', color: '#fbbf24', textTransform: 'uppercase', letterSpacing: '0.05em', marginBottom: '9px' }}>
            What you get with SEED Premium:
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '7px' }}>
            {selectedPlan.features.map((feat, idx) => (
              <div key={idx} style={{ display: 'flex', alignItems: 'center', gap: '9px', fontSize: '12.5px', color: '#d1d5db' }}>
                <span
                  style={{
                    width: '17px',
                    height: '17px',
                    borderRadius: '50%',
                    background: 'rgba(16, 185, 129, 0.15)',
                    color: '#10b981',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    flexShrink: 0,
                  }}
                >
                  <FaCheck size={8} />
                </span>
                <span>{feat}</span>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Secure Browser Lockdown Notice */}
      <div
        style={{
          background: 'rgba(245, 158, 11, 0.08)',
          border: '1px solid rgba(245, 158, 11, 0.25)',
          borderRadius: '10px',
          padding: '11px 14px',
          marginBottom: '14px',
          fontSize: '12.5px',
          color: '#fef3c7',
          lineHeight: '1.45',
          display: 'flex',
          alignItems: 'flex-start',
          gap: '10px',
        }}
      >
        <FaLock style={{ color: '#f59e0b', marginTop: '2px', flexShrink: 0 }} />
        <div>
          <strong>How to Subscribe:</strong> Please open <strong>https://seedit.site</strong> in your regular desktop browser to complete your subscription. SEED-SEB does not open external web browsers for security reasons. Once purchased, click the button below to verify and unlock your account.
        </div>
      </div>

      {/* Inline Subscription Verification Status Container */}
      {statusMsg && (
        <div
          role="status"
          style={{
            padding: '11px 14px',
            borderRadius: '10px',
            background: statusMsg.type === 'success' ? 'rgba(16, 185, 129, 0.15)' : 'rgba(239, 68, 68, 0.12)',
            border: `1px solid ${statusMsg.type === 'success' ? 'rgba(16, 185, 129, 0.35)' : 'rgba(239, 68, 68, 0.35)'}`,
            color: statusMsg.type === 'success' ? '#34d399' : '#f87171',
            fontSize: '12.5px',
            fontWeight: '600',
            marginBottom: '14px',
            textAlign: 'left',
            lineHeight: '1.45',
          }}
        >
          {statusMsg.text}
        </div>
      )}

      {/* Action Footer */}
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: '12px',
          flexWrap: 'wrap',
        }}
      >
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: '6px',
            fontSize: '11.5px',
            color: '#94a3b8',
          }}
        >
          <FaShieldAlt color="#10b981" /> Exam lockdown active: External browser links are disabled.
        </div>

        <div style={{ display: 'flex', gap: '10px', flexWrap: 'wrap' }}>
          <button
            type="button"
            onClick={handleVerifyStatus}
            disabled={verifying}
            style={{
              padding: '11px 22px',
              borderRadius: '10px',
              background: 'linear-gradient(135deg, #f59e0b 0%, #d97706 100%)',
              color: '#000000',
              fontWeight: '800',
              fontSize: '13.5px',
              border: 'none',
              cursor: verifying ? 'not-allowed' : 'pointer',
              boxShadow: '0 4px 14px rgba(245, 158, 11, 0.3)',
              display: 'inline-flex',
              alignItems: 'center',
              justifyContent: 'center',
              gap: '8px',
              opacity: verifying ? 0.75 : 1,
              transition: 'all 0.15s ease',
            }}
          >
            <FaSyncAlt size={12} className={verifying ? 'fa-spin' : ''} />
            {verifying ? 'Verifying Subscription...' : 'Verify Subscription Status'}
          </button>

          {typeof onClose === 'function' && (
            <button
              type="button"
              onClick={onClose}
              style={{
                padding: '11px 18px',
                borderRadius: '10px',
                background: 'rgba(255, 255, 255, 0.08)',
                border: '1px solid rgba(255, 255, 255, 0.15)',
                color: '#cbd5e1',
                fontWeight: '700',
                fontSize: '13.5px',
                cursor: 'pointer',
              }}
            >
              Hide
            </button>
          )}
        </div>
      </div>
    </section>
  );
}

export default SubscriptionVerificationContainer;
